# Notifications

rennma can let you know when the balance of the day is there: in the morning as soon as Garmin has the night, in the evening at a time you choose. It uses Web Push, the standard way installed web apps send notifications, so no app store and no extra service is needed.

## What it says

*Morning balance: See what suits today.* and *Evening balance: Looking back on today and ahead to tomorrow.* The words are the same for everybody and on every day: no values, no session, and nothing about an illness, an injury, a vacation or the period. A lock screen is read by others too. A tap opens *Today*.

## When it comes

- **Morning:** from 5:00 on rennma looks for the night and sends the notification as soon as it has arrived from Garmin. How soon that is depends on when the watch syncs; rennma asks Garmin every 15 minutes during this time. Without a night it comes at the latest time you set (9:00 unless you change it).
- Who has already said how they feel, or skipped the question, gets none that morning.
- **Evening:** at the time you set (20:30 unless you change it).
- Each comes **at most once a day**. If the server was down at that time, it catches up for 15 minutes; after that the notification is dropped.
- The times are on the clock of the instance (`DEFAULT_TIMEZONE`) and count for all your devices.

## Turning it on

*Profile → Notifications*: morning and evening are two switches, for this device. The browser asks for permission only after you turn one on. **Send a test** checks the whole chain. The other devices that get notifications are listed below and can be removed there.

Logging out on a device, or ending its session under *Devices*, turns its notifications off; deleting the account removes all of them. A login that simply expires keeps them.

| Device | Works |
|---|---|
| Android: Chrome, Edge, Firefox, Samsung Internet | yes, also without installing the app |
| Windows, macOS, Linux: Chrome, Edge, Firefox, Safari 16+ | yes, while the browser runs |
| **iPhone and iPad (iOS/iPadOS 16.4 or later)** | **only from the home screen**, not in Safari itself |
| iOS before 16.4 | no |

On an iPhone: open rennma in Safari, Share → **Add to Home Screen**, open it from the icon, log in there and turn the notifications on. A **Focus** mode can hold them back.

## When none arrive

- **"Notifications … are blocked on this device":** permission was refused once. Allow it in the browser's site settings (iPhone: Settings → Notifications → rennma) and open the profile again.
- **The test arrives, the morning does not:** you may have answered the question before the night was there. Otherwise look at *Profile → Garmin*: when was the last sync?
- **Nothing at all on Android:** battery optimisation can delay the browser's notifications; allow it to run in the background.
- **"The notification did not go out":** the server could not reach the push service. It needs outgoing HTTPS to the hosts listed under `PUSH_ALLOWED_HOSTS` in the [configuration](configuration.md).

## Privacy

A notification travels through the push service of the browser's maker: Google (Chrome, Android), Apple (Safari, iPhone), Mozilla (Firefox) or Microsoft (Edge on Windows). It is end-to-end encrypted (RFC 8291): the service sees that something is sent to a device and when, not what. rennma stores per device the push address, its public keys and the kind of device for the list.

## For operators

- `PUSH_ENABLED=false` turns notifications off for the whole instance.
- On first use rennma creates a key pair (VAPID) and stores it **in the database**, so backups include it. After starting with a fresh database, devices get nothing until notifications are turned on again there.
- The job runs inside the app process and checks once a minute: exactly one instance (see [Limits](configuration.md#limits)).
- `PUSH_CONTACT` is what the push services see as the contact (default: `PUBLIC_URL`). Apple requires a `mailto:` or `https://` address.
