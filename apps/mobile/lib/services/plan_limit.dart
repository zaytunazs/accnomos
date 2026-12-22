import 'dart:convert';

import 'package:flutter/material.dart';

import '../theme.dart';
import 'navigation.dart';
import 'plan_access.dart';
import 'store_policy.dart';

/// Where plans, cards and top-ups are managed, in words and never as a link
/// ([StorePolicy]).
const planBillingPlace = 'accnomos.com, under Settings, Plan & billing';

/// A refused request: HTTP 402 from the runtime
/// (services/runtime/app/billing/service.py), top level or under `detail`:
///
/// * `{"code": "plan_limit", "counter", "limit", "used", "upgrade_url", "detail"}`:
///   an allowance is used up;
/// * `{"code": "read_only", "status", "locked", "locks_at", "upgrade_url",
///   "detail"}`: a payment was missed, or the trial or plan ended, so the books
///   can be viewed and exported but nothing added; after 30 days (`locked`)
///   nothing opens until they pay (services/plan_access.dart).
///
/// The same bodies the web's `lib/plan-limit.ts` reads.
class PlanLimitInfo {
  const PlanLimitInfo(
      {this.code = 'plan_limit',
      this.counter,
      this.limit,
      this.used,
      this.status,
      this.locked = false,
      this.locksAt,
      this.detail});

  /// `plan_limit` or `read_only`.
  final String code;

  /// docs, ask, invoices, bank_feeds, users, marketplaces, payroll_employees,
  /// autopilot_rules (plan_limit only).
  final String? counter;
  final int? limit;
  final int? used;

  /// past_due, trial_ended or cancelled (read_only only).
  final String? status;

  /// The 30 read-only days are over (read_only only).
  final bool locked;

  /// When read-only turns into locked.
  final DateTime? locksAt;

  /// The runtime's own sentence.
  final String? detail;

  bool get readOnly => code == 'read_only';

  static PlanLimitInfo _readOnly(Map<dynamic, dynamic> from) {
    String? text(Object? v) => v is String && v.isNotEmpty ? v : null;
    return PlanLimitInfo(
      code: 'read_only',
      status: text(from['status']),
      locked: from['locked'] == true,
      locksAt: DateTime.tryParse(text(from['locks_at']) ?? ''),
      detail: text(from['detail']),
    );
  }

  /// The same news from `GET /account`; null for an account in good standing.
  static PlanLimitInfo? ofAccount(Map<String, dynamic> account) =>
      account['read_only'] == true || account['locked'] == true ? _readOnly(account) : null;

  /// Null unless [status] is 402 and the body is `plan_limit` or `read_only`.
  static PlanLimitInfo? parse(int status, String body) {
    if (status != 402) return null;
    Object? decoded;
    try {
      decoded = json.decode(body);
    } catch (_) {
      return null;
    }
    if (decoded is! Map) return null;
    final detail = decoded['detail'];
    final inner = detail is Map ? detail : decoded;
    String? text(Object? v) => v is String && v.isNotEmpty ? v : null;
    int? whole(Object? v) => v is int ? v : null;
    switch (inner['code']) {
      case 'plan_limit':
        return PlanLimitInfo(
          counter: text(inner['counter']),
          limit: whole(inner['limit']),
          used: whole(inner['used']),
          detail: text(inner['detail']),
        );
      case 'read_only':
        return _readOnly(inner);
    }
    return null;
  }

  static const _words = {
    'docs': 'AI-read documents',
    'ask': 'Ask questions',
    'invoices': 'sales invoices and quotes',
    'bank_feeds': 'live bank feeds',
    'users': 'users',
    'marketplaces': 'marketplace connections',
    'payroll_employees': 'payroll employees',
    'autopilot_rules': 'Autopilot rules',
  };
  static const _monthly = {'docs', 'ask', 'invoices'};
  static const _nothingLost =
      'Nothing is lost: you can still approve, edit and export everything already in your books.';

  String get _why => switch (status) {
        'past_due' => 'Your last payment did not go through',
        'cancelled' => 'Your plan has ended',
        _ => 'Your free trial has ended',
      };

  /// The dialog's title.
  String get title => !readOnly
      ? "You have reached your plan's limit"
      : locked
          ? 'Your account is locked'
          : _why;

  /// Where to go next. Shown only where [StorePolicy.purchaseHintsAllowed].
  String get webHint => !readOnly
      ? 'You can buy 100 more documents or change plan at $planBillingPlace. '
          'Usage resets on the 1st of each month.'
      : status == 'past_due'
          ? 'To pay, go to $planBillingPlace.'
          : 'To choose a plan, go to $planBillingPlace.';

  static const _months = [
    'January', 'February', 'March', 'April', 'May', 'June', 'July', //
    'August', 'September', 'October', 'November', 'December',
  ];

  /// Friendly, never blaming. Never mentions
  /// buying or a website: [PlanLimitDialog] adds that only where
  /// [StorePolicy.purchaseHintsAllowed].
  String get sentence {
    if (readOnly) {
      if (locked) return '$_why, so your account is locked. Nothing has been deleted.';
      final at = locksAt?.toLocal();
      final until = at == null ? 'for 30 days' : 'until ${at.day} ${_months[at.month - 1]} ${at.year}';
      return '$_why, so your books are read-only $until, then locked. '
          'Everything is still there: you can view and export it.';
    }
    final what = _words[counter];
    if (what == null) return 'You have reached a limit on your plan. $_nothingLost';
    if (limit == 0) return 'Your plan does not include $what. $_nothingLost';
    final all = limit == null ? 'all of' : 'all $limit of';
    final lead = _monthly.contains(counter)
        ? "You have used $all this month's $what on your plan."
        : 'Your plan allows ${limit ?? 'a set number of'} $what, and that many are already set up.';
    return '$lead $_nothingLost';
  }
}

/// The one dialog for every 402 (plan limit or read-only), shown over whatever
/// screen is open.
class PlanLimit {
  PlanLimit._();

  static bool _showing = false;

  /// Test hook: the last limit shown.
  static PlanLimitInfo? last;

  static Future<void> show(PlanLimitInfo info, {BuildContext? context}) async {
    last = info;
    if (info.locked) {
      PlanAccess.locked.value = info; // its own screen, not a dialog over each refused read
      return;
    }
    final ctx = context ?? appNavigatorKey.currentContext;
    if (ctx == null || _showing) return;
    _showing = true;
    try {
      await showDialog<void>(
        context: ctx,
        builder: (_) => PlanLimitDialog(info: info),
      );
    } finally {
      _showing = false;
    }
  }
}

class PlanLimitDialog extends StatelessWidget {
  const PlanLimitDialog({super.key, required this.info, this.purchaseHintsAllowed});

  final PlanLimitInfo info;

  /// Test seam for [StorePolicy.purchaseHintsAllowed]. On iOS the dialog
  /// says what happened and what still works, with no price or website
  /// (App Store Review Guidelines 3.1.1 and 3.1.3).
  final bool? purchaseHintsAllowed;

  @override
  Widget build(BuildContext context) {
    final hints = purchaseHintsAllowed ?? StorePolicy.purchaseHintsAllowed;
    final String? next = hints
        ? info.webHint
        : info.readOnly
            ? null
            : 'Usage resets on the 1st of each month.';
    return AlertDialog(
      key: const Key('plan-limit-dialog'),
      title: Text(info.title),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(info.sentence),
          if (next != null) ...[
            const SizedBox(height: 8),
            Text(next, style: const TextStyle(color: AccnomosColors.muted)),
          ],
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('OK'),
        ),
      ],
    );
  }
}
