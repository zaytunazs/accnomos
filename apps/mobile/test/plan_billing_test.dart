import 'package:accnomos_mobile/screens/more_screen.dart';
import 'package:accnomos_mobile/screens/report_problem_sheet.dart';
import 'package:accnomos_mobile/screens/locked_screen.dart';
import 'package:accnomos_mobile/services/plan_access.dart';
import 'package:accnomos_mobile/services/plan_limit.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  group('402 plan_limit and read_only', () {
    const limitBody =
        '{"code":"plan_limit","counter":"docs","limit":50,"used":50,"upgrade_url":"https://accnomos.com/settings/billing","detail":"You have used 50 of 50."}';
    const readOnlyBody =
        '{"code":"read_only","status":"trial_ended","upgrade_url":"https://accnomos.com/settings/billing","detail":"Your free trial has ended."}';

    test('the runtime\'s bodies are read, top level or under detail, and only for 402', () {
      final a = PlanLimitInfo.parse(402, limitBody)!;
      expect([a.code, a.counter, a.limit, a.used, a.detail],
          ['plan_limit', 'docs', 50, 50, 'You have used 50 of 50.']);
      expect(
          PlanLimitInfo.parse(402, '{"detail":{"code":"plan_limit","counter":"ask","limit":100,"used":100}}')
              ?.counter,
          'ask');
      final r = PlanLimitInfo.parse(402, readOnlyBody)!;
      expect([r.readOnly, r.status], [true, 'trial_ended']);
      expect(PlanLimitInfo.parse(500, limitBody), isNull);
      expect(PlanLimitInfo.parse(402, '{"code":"other"}'), isNull);
      expect(PlanLimitInfo.parse(402, '{"detail":"Payment required"}'), isNull);
      expect(PlanLimitInfo.parse(402, 'not json'), isNull);
    });

    test('the sentences are friendly, name the limit, and say when read-only becomes locked', () {
      final docs = PlanLimitInfo.parse(402, limitBody)!;
      expect(docs.sentence, contains("all 50 of this month's AI-read documents"));
      expect(docs.sentence, contains('approve, edit and export'));
      expect(const PlanLimitInfo(counter: 'marketplaces', limit: 0).sentence,
          contains('does not include marketplace connections'));
      expect(const PlanLimitInfo(counter: 'bank_feeds', limit: 3).sentence,
          contains('allows 3 live bank feeds'));
      final ro = PlanLimitInfo.parse(402, readOnlyBody)!;
      expect(ro.title, 'Your free trial has ended');
      expect(ro.sentence, contains('read-only'));
      expect(const PlanLimitInfo(code: 'read_only', status: 'cancelled').title,
          'Your plan has ended');
      final missed = PlanLimitInfo.ofAccount(
          {'read_only': true, 'locked': false, 'status': 'past_due', 'locks_at': '2027-01-21T12:00:00+00:00'})!;
      expect(missed.title, 'Your last payment did not go through');
      expect(missed.sentence, contains('read-only until 21 January 2027, then locked'));
      final gone = PlanLimitInfo.ofAccount({'read_only': true, 'locked': true, 'status': 'past_due'})!;
      expect(gone.title, 'Your account is locked');
      expect(gone.sentence, contains('Nothing has been deleted'));
      expect(PlanLimitInfo.ofAccount({'read_only': false, 'locked': false, 'status': 'active'}), isNull);
      for (final i in [docs, ro, missed, gone]) {
        expect(i.sentence, isNot(contains('web')));
        expect(i.sentence, isNot(contains('£')));
      }
    });

    Future<void> openDialog(WidgetTester tester, PlanLimitInfo info,
        {required bool hints}) async {
      await tester.pumpWidget(MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => TextButton(
              onPressed: () => showDialog<void>(
                context: context,
                builder: (_) => PlanLimitDialog(
                  info: info,
                  purchaseHintsAllowed: hints,
                ),
              ),
              child: const Text('go'),
            ),
          ),
        ),
      ));
      await tester.tap(find.text('go'));
      await tester.pumpAndSettle();
    }

    for (final (body, next) in [
      (limitBody, 'You can buy 100 more documents or change plan at accnomos.com'),
      (readOnlyBody, 'To choose a plan, go to accnomos.com'),
    ]) {
      testWidgets('Android: names the website in words, with no link (${body.substring(9, 18)})',
          (tester) async {
        await openDialog(tester, PlanLimitInfo.parse(402, body)!, hints: true);
        expect(find.textContaining(next), findsOneWidget);
        // Google Play allows no button that leads to a page where people can pay.
        expect(find.descendant(
                of: find.byType(AlertDialog),
                matching: find.byWidgetPredicate((w) => w is ButtonStyleButton)), findsOneWidget);
        await tester.tap(find.text('OK'));
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('plan-limit-dialog')), findsNothing);
      });
    }

    for (final body in [limitBody, readOnlyBody]) {
      testWidgets('iOS: no website and no price (${body.substring(9, 18)})',
          (tester) async {
        await openDialog(tester, PlanLimitInfo.parse(402, body)!, hints: false);
        expect(find.byKey(const Key('plan-limit-dialog')), findsOneWidget);
        expect(find.textContaining('accnomos.com'), findsNothing);
        expect(find.textContaining('web'), findsNothing);
        expect(find.textContaining('buy'), findsNothing);
        expect(find.textContaining('£'), findsNothing);
        expect(find.textContaining('Choose a plan'), findsNothing);
        await tester.tap(find.text('OK'));
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('plan-limit-dialog')), findsNothing);
      });
    }
  });

  group('a missed payment', () {
    tearDown(() {
      PlanAccess.fetch = null;
      PlanAccess.locked.value = null;
      PlanLimit.last = null;
    });

    Map<String, dynamic> account({bool locked = false}) =>
        {'read_only': true, 'locked': locked, 'status': 'past_due', 'locks_at': '2027-01-21T12:00:00+00:00'};

    test('reminds on opening, locks after 30 days and opens again once paid', () async {
      PlanAccess.fetch = () async => account();
      await PlanAccess.check();
      expect(PlanLimit.last?.status, 'past_due');
      expect(PlanAccess.locked.value, isNull);
      PlanLimit.last = null;
      await PlanAccess.check(remind: false);
      expect(PlanLimit.last, isNull);
      PlanAccess.fetch = () async => account(locked: true);
      await PlanAccess.check();
      expect(PlanAccess.locked.value?.locked, isTrue);
      PlanAccess.fetch = () async => throw Exception('offline');
      await PlanAccess.check();
      expect(PlanAccess.locked.value, isNotNull);
      PlanAccess.fetch = () async => {'read_only': false, 'locked': false, 'status': 'active'};
      await PlanAccess.check();
      expect(PlanAccess.locked.value, isNull);
    });

    testWidgets('the locked screen says where to pay on Android, with no link, and says no more on iOS',
        (tester) async {
      final info = PlanLimitInfo.ofAccount(account(locked: true))!;
      Widget screen(bool hints) =>
          MaterialApp(home: LockedScreen(info: info, purchaseHintsAllowed: hints));
      await tester.pumpWidget(screen(true));
      expect(find.text('Your account is locked'), findsOneWidget);
      expect(find.textContaining('To pay, go to accnomos.com'), findsOneWidget);
      expect(find.byType(FilledButton), findsNothing);
      await tester.pumpWidget(screen(false));
      expect(find.textContaining('accnomos.com'), findsNothing);
      expect(find.textContaining('web'), findsNothing);
      expect(find.byKey(const Key('locked-check')), findsOneWidget);
    });
  });

  test('Plan & billing is left out where the store lets the app say nothing about it', () {
    expect(accountEntries(true).map((e) => e.title),
        ['Plan & billing', 'Help', 'Contact support', 'Report a problem']);
    expect(accountEntries(false).map((e) => e.title), ['Help', 'Contact support', 'Report a problem']);
  });

  test('More ends with Plan & billing, Help, Contact support and Report a problem, for every kind of books', () {
    for (final entries in [moreEntries(null), moreEntries(null, household: true)]) {
      final titles = entries.map((e) => e.title).toList();
      expect(titles.sublist(titles.length - 4),
          ['Plan & billing', 'Help', 'Contact support', 'Report a problem']);
      expect(entries.last.action, isNotNull);
    }
  });

  testWidgets('Report a problem sends the message', (tester) async {
    String? sent;
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: ReportProblemSheet(send: (m) async {
          sent = m;
          return 'b-1';
        }),
      ),
    ));
    await tester.tap(find.byKey(const Key('report-send')));
    await tester.pump();
    expect(find.byKey(const Key('report-error')), findsOneWidget); // too short
    await tester.enterText(find.byKey(const Key('report-message')), 'The camera freezes on Review.');
    await tester.tap(find.byKey(const Key('report-send')));
    await tester.pumpAndSettle();
    expect(sent, 'The camera freezes on Review.');
    expect(find.byKey(const Key('report-sent')), findsOneWidget);
  });
}
