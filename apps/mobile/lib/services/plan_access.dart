import 'dart:async';

import 'package:flutter/foundation.dart';

import 'auth.dart';
import 'books.dart' show booksClient;
import 'demo.dart';
import 'plan_limit.dart';
import 'settings.dart';

/// Whether the signed-in person can use their books. After a missed payment,
/// or when a trial or plan ends, everything is read-only for 30 days, with a
/// reminder each time the app is opened, and then locked until they pay
/// (services/runtime/app/billing/service.py; the web's `lib/access.ts`).
class PlanAccess {
  PlanAccess._();

  /// Set while the account is locked: the app shows `LockedScreen`.
  static final ValueNotifier<PlanLimitInfo?> locked = ValueNotifier(null);

  /// Coming back to the app after this long counts as opening it again.
  static const reopened = Duration(minutes: 5);

  /// Test seam for `GET /account`.
  @visibleForTesting
  static Future<Map<String, dynamic>> Function()? fetch;

  static Future<Map<String, dynamic>?> _account() async {
    final fake = fetch;
    if (fake != null) return fake();
    if (Demo.active) return null;
    final auth = AuthService();
    final account = await auth.account();
    if (account == null) return null;
    return (await booksClient(await AppSettings.load(), auth, account)).planAccount();
  }

  /// Reads the account; reminds when the books are read-only and [remind].
  /// Never throws: when it can't be read the app carries on, and the runtime
  /// still refuses what it must.
  static Future<void> check({bool remind = true}) async {
    try {
      final account = await _account();
      if (account == null) {
        locked.value = null;
        return;
      }
      final info = PlanLimitInfo.ofAccount(account);
      locked.value = info != null && info.locked ? info : null;
      if (info != null && !info.locked && remind) unawaited(PlanLimit.show(info));
    } catch (_) {
      // Offline, or an older runtime.
    }
  }
}
