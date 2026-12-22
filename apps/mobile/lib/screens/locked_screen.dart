import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../services/plan_access.dart';
import '../services/plan_limit.dart';
import '../services/store_policy.dart';
import '../theme.dart';
import 'settings_screen.dart';

/// In place of the tabs once the 30 read-only days are over
/// (services/plan_access.dart). On iOS it says what happened with no price,
/// link or "on the web" ([StorePolicy.purchaseLinksAllowed]).
class LockedScreen extends StatefulWidget {
  const LockedScreen({super.key, required this.info, this.open, this.purchaseLinksAllowed});

  final PlanLimitInfo info;

  /// Test seams.
  final Future<void> Function(Uri uri)? open;
  final bool? purchaseLinksAllowed;

  @override
  State<LockedScreen> createState() => _LockedScreenState();
}

class _LockedScreenState extends State<LockedScreen> {
  bool _checking = false;

  Future<void> _check() async {
    setState(() => _checking = true);
    await PlanAccess.check();
    if (mounted) setState(() => _checking = false);
  }

  @override
  Widget build(BuildContext context) {
    final links = widget.purchaseLinksAllowed ?? StorePolicy.purchaseLinksAllowed;
    return Scaffold(
      key: const Key('account-locked'),
      appBar: AppBar(
        title: const Text('Accnomos'),
        actions: [
          IconButton(
            icon: const Icon(Icons.settings_outlined),
            tooltip: 'Settings',
            onPressed: () => Navigator.of(context)
                .push(MaterialPageRoute<void>(builder: (_) => const SettingsScreen())),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text(widget.info.title, style: Theme.of(context).textTheme.headlineSmall),
            const SizedBox(height: 12),
            Text(widget.info.sentence),
            const SizedBox(height: 12),
            const Text('Your documents and books are in your own OneDrive or Google Drive.',
                style: TextStyle(color: AccnomosColors.muted)),
            const SizedBox(height: 20),
            if (links) ...[
              FilledButton(
                key: const Key('locked-open-web'),
                onPressed: () => (widget.open ??
                    (u) => launchUrl(u, mode: LaunchMode.externalApplication))(Uri.parse(planBillingUrl)),
                child: Text(widget.info.webAction),
              ),
              const SizedBox(height: 8),
            ],
            OutlinedButton(
              key: const Key('locked-check'),
              onPressed: _checking ? null : _check,
              child: Text(_checking ? 'Checking…' : 'Check again'),
            ),
          ],
        ),
      ),
    );
  }
}
