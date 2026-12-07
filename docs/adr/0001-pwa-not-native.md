# ADR 0001: Installable PWA instead of Flutter / React Native

Status: Accepted (2026-12-07, devvvv)

## Context
Staff use Android phones and iPhones. The business does not want to publish on the Play Store or
App Store. One developer must build and maintain it.

## Options
1. **Flutter**: one codebase; Android APK can be sideloaded; iPhone cannot install outside the
   App Store except TestFlight (via App Store Connect, 90-day builds), Ad Hoc (paid account,
   per-device registration, max 100) or Enterprise (not available to a proprietorship).
2. **React Native / Expo**: same Apple limits.
3. **PWA**: web app installed from the browser on Android (Chrome) and iPhone (Safari, iOS 16.4+
   for push). Same code runs on desktop.

## Decision
Option 3. The staff app is a React + Vite PWA sharing the stack with the website (ADR 0005).

## Consequences
- Install is a link; updates are instant; one language for everything.
- iPhone install is manual (Share → Add to Home Screen); the app shows instructions.
- No Bluetooth printing on iPhone; print via share sheet or desktop.
- Escape hatch: Capacitor wrapper for store apps, Bubblewrap for an Android APK, same code.
