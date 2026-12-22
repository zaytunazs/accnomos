import 'package:flutter/material.dart';

import '../services/plan_access.dart';
import '../services/plan_limit.dart';
import '../services/store_policy.dart';
import '../theme.dart';
import 'settings_screen.dart';

/// In place of the tabs once the 30 read-only days are over
/// (services/plan_access.dart). It never links to the plan page, and on iOS it
/// doesn't name the website either ([StorePolicy.purchaseHintsAllowed]).
class LockedScreen extends StatefulWidget {
  const LockedScreen({super.key, required this.info, this.purchaseHintsAllowed});

  final PlanLimitInfo info;

  /// Test seam.
  final bool? purchaseHintsAllowed;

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
    final hints = widget.purchaseHintsAllowed ?? StorePolicy.purchaseHintsAllowed;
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
            if (hints) ...[
              const SizedBox(height: 12),
              Text('${widget.info.webHint} Then come back and tap Check again.'),
            ],
            const SizedBox(height: 12),
            const Text('Your documents and books are in your own OneDrive or Google Drive.',
                style: TextStyle(color: AccnomosColors.muted)),
            const SizedBox(height: 20),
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
