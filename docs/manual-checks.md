# Manual checks

The automated tests (see [Development](development.md)) run in Chromium and in WebKit on an iPhone screen, against a stand-in for Garmin. What they cannot do is done by hand on a real iPhone, with a real key, before every release that is not a release candidate. Note the date, the iOS version and what failed; a failure is fixed in another release candidate.

## Installed app

1. **Install:** open the address in Safari, Share → Add to Home Screen. The icon and the name are right; the app opens without Safari's bars and stays logged in after closing it.
2. **Light and dark:** switch the phone between them; the page and the bar behind the clock follow.
3. **Text size:** Settings → Display → Text Size to the largest step. *Today*, *History*, an activity and the profile stay usable, nothing is cut off, no numbers above the columns run into each other.
4. **Offline:** airplane mode: the last state shows with the banner above it; back online it is current again.

## The real Garmin

1. **Key:** create one in Garmin Connect, enter it with its last day. The import starts by itself; the page counts the activities as they come.
2. **Complete:** the number of activities is the one Garmin Connect shows; the hours of a week and one activity with all its values match Garmin Connect.
3. **New activity:** record one on the watch and sync the watch. *Sync now* brings it; without the button it is there within two hours.
4. **Changed and deleted:** change the kind of an activity of the last days at Garmin, and delete another. After two syncs both are right here.
5. **Deleted key:** delete the key at Garmin. When the token of the day has ended (at most 24 hours later) the page says that Garmin refuses the key; the activities are still here.

6. **Nights and days (never run against the real Garmin yet):** after the first sync, *Recovery* shows sleep, HRV, resting heart rate and Body Battery of the last nights as Garmin Connect does. Compare three nights. A value Garmin Connect does not have reads *no data*, and while Garmin has no HRV range yet the tile says *Garmin is still learning*. The log has no line starting with "Garmin connection … no": it would name the value Garmin answers differently than recorded in [garmin.md](garmin.md).
7. **Heart rate zones:** a session with targets for the heart rate, without own thresholds, names the zones Garmin Connect shows (*Heart rate zones* in the user settings).

## The plan

1. **Workout files (not tried on a device yet):** download a session with intervals for each device offered, copy it to the device, open it there. Name, order, durations, repetitions and targets match the page. Until this has passed the page says so.
2. **Calendar:** subscribe with the iPhone's calendar and one other. The sessions are on the right days; move one here, refresh the calendar: it moves there. After the key is revoked nothing new arrives.
3. **Sunday evening:** after 18:00 the next week is there without opening the app.
4. **Matching:** a planned run and a recorded run of the same day are one entry with a tick; the page of the session names the activity.

## The balance of the day

1. **Morning:** after a night with the watch, answer how you feel. Sleep, HRV and resting heart rate are those of Garmin Connect; the sentence about the session fits them.
2. **Evening:** after 18:00 steps, floors, Body Battery and stress are those Garmin Connect shows at the time of the last sync, and today's activity is counted.
3. **Taking back:** make a session easier, look at it in the calendar and as a workout file, take it back: both are as before.

## Notifications (never tried on a real device yet)

1. **iPhone:** in Safari the sheet *Notifications* says that rennma has to be on the home screen. Opened from there, turn on *In the morning*: iOS asks for permission, *Send a test* arrives with the app's icon and name.
2. **Tapping it** opens *Today*, with rennma closed, in the background and open on another page.
3. **Android:** the same with Chrome; the small sign in the status bar is rennma's, not a white square.
4. **Morning and evening:** the morning one comes after the watch has synced the night, the evening one at its time, each once. Neither says a value.
5. **Logging out** on the phone: the next one does not come.

## VoiceOver

Settings → Accessibility → VoiceOver on. Swipe right and left to move, double-tap to act. A step passes when everything can be reached by swiping, every control says what it is and its state, and nothing is read twice or without meaning.

1. **Log in.** The name of the page is read after every change of page; *Today* is read as *Today*, the date as the heading.
2. **Today and History:** each column is read as one sentence with its day, week or month and the time of each sport, not as a field of pictures. The span that is chosen is read as selected.
3. **An activity:** each reading is read with its name; the zones are a list with their times.
4. **Plan and session:** each day is read as a heading with its date, each session with sport, kind, time and state. The buttons for moving read the whole day.
5. **Recovery:** the five buttons are read as "1: bad" to "5: very good" with the chosen one as selected; the new level is read after a choice; every tile without a value says so.
6. **Profile → Garmin:** the state of the key is read, both fields say what they are for, and the result of entering a key is read by itself.
