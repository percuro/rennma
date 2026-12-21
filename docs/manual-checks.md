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

## VoiceOver

Settings → Accessibility → VoiceOver on. Swipe right and left to move, double-tap to act. A step passes when everything can be reached by swiping, every control says what it is and its state, and nothing is read twice or without meaning.

1. **Log in.** The name of the page is read after every change of page; *Today* is read as *Today*, the date as the heading.
2. **Today and History:** each column is read as one sentence with its day, week or month and the time of each sport, not as a field of pictures. The span that is chosen is read as selected.
3. **An activity:** each reading is read with its name; the zones are a list with their times.
4. **Profile → Garmin:** the state of the key is read, both fields say what they are for, and the result of entering a key is read by itself.
