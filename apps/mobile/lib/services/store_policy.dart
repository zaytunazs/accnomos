import 'package:flutter/foundation.dart';

/// What the app store a build ships through allows the app to say about
/// paying for Accnomos. The app never sells anything and never links to the
/// web's plan page, on any phone.
///
/// * Google Play (Payments policy, sections 2 and 4, and "Understanding Google
///   Play's payments policy", read 22 December 2026): no button or link to a
///   page where people can pay, but plain words such as "go to our website to
///   upgrade" are fine. Links need Google's external-links programme, and its
///   fee on what customers pay.
/// * App Store (docs/IOS_APP_STORE.md, "Payments"; Guidelines 3.1.1 and
///   3.1.3): not even the words. The app says what happened and no more.
class StorePolicy {
  StorePolicy._();

  /// Whether the app may say that plans are managed on the website.
  static bool purchaseHintsAllowedOn(TargetPlatform platform) =>
      platform != TargetPlatform.iOS;

  /// [purchaseHintsAllowedOn] for this device.
  static bool get purchaseHintsAllowed =>
      purchaseHintsAllowedOn(defaultTargetPlatform);
}
