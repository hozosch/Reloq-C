# ReLoq C on Linux

ReLoq C runs on 64-bit Intel and AMD (`x64`) and 64-bit ARM (`arm64`, also called AArch64) Linux systems in two ways. Pick the package that matches `uname -m`: `x86_64` needs `x64`, `aarch64` needs `arm64`. 32-bit ARM and BT Speak Pro are outside the currently tested targets.

- **Speech Dispatcher module** `reloq`, for Orca and every other program that speaks through Speech Dispatcher. It comes in `reloq-c-linux-<arch>-<version>.tar.gz`.
- **Linda add-on** `reloq-c-synth-linux-<arch>-<version>.nvda-addon`, for [Linda](https://github.com/Mudb0y/linda), the NVDA port to Linux. It has the same voices, settings, dictionaries and update checks as the NVDA add-on on Windows.

Both contain the same C engine as the Windows and Android packages, with all sixteen language variants including Central Catalan and the eight voice presets.

## Requirements

- A 64-bit Intel, AMD or ARM processor.
- The GNU C library 2.35 or later, as in Ubuntu 22.04, Debian 12, Fedora 36 or newer.
- For the module: Speech Dispatcher 0.11 or later.
- To update its pronunciation dictionaries: Python 3 and an internet connection.
- For the add-on: Linda.

## Speech Dispatcher module

Unpack the archive and run the installer from its directory:

```sh
tar xf reloq-c-linux-<arch>-<version>.tar.gz
cd reloq-c-linux-<arch>-<version>
sudo ./install.sh --system    # for every user
./install.sh --user           # or for yourself only, without root
```

The installer does not restart Speech Dispatcher, because a restart briefly stops the speech you may be using. Restart it when you are ready, for example with `killall speech-dispatcher`; it starts again the next time a program speaks. Then choose **reloq** as the speech synthesizer in Orca's voice settings, or try it:

```sh
spd-say -o reloq "Hello from ReLoq C"
spd-say -o reloq -l de -y "Shelly (German)" "Guten Tag"
```

### Voices

Each language offers the eight presets, named `<Preset> (<Language>)`, for example `Reed (American English)` or `Grandma (Greek)`. `spd-say -o reloq -L` lists them. A screen reader that selects a voice type rather than a name gets Reed for male 1, Rocko for male 2, Glen for male 3, Shelly for female 1, Sandy for female 2, Grandma for female 3 and Bobby for a child voice.

Set `VolumeBoost` in `reloq.conf` to 0 (off, the default), 3, 6, 9, 12 or 16 dB.
A peak limiter controls loud sounds. In Linda choose **Volume boost** in the speech settings.

Speech Dispatcher's rate, pitch, pitch range and volume work relative to the preset. Rate 0 is the engine's normal speed; the top of the range reaches the NVDA add-on's rate boost.

### Settings

Settings that Speech Dispatcher does not send, such as the sample rate, pause shortening, mellow mode, question intonation and pronunciation dictionaries, are in `reloq.conf`: `/etc/speech-dispatcher/modules/reloq.conf` for a system installation or `~/.config/speech-dispatcher/modules/reloq.conf` for a user installation. Each setting is explained there. An update keeps your edited file.

The community pronunciation dictionaries for German and American English are installed with the module. To use them, remove the `#` before the `DictionaryDirectory` line in `reloq.conf` and restart Speech Dispatcher.

To update these dictionaries from the current community `master` branch, run:

```sh
~/.local/bin/reloq-dictionaries-update --user  # user installation
sudo reloq-dictionaries-update --system   # system installation
```

The command downloads and verifies a complete snapshot before updating the installed files. It preserves volumes you have edited, removed, or supplied yourself and reports their names. It does not enable dictionaries if they are disabled, change a custom `DictionaryDirectory`, or interrupt speech. The running ReLoq 2.3.1 module reloads enabled dictionaries on the next utterance; after upgrading from an older version, first restart Speech Dispatcher so the new module is running. If you use a different dictionary directory, specify it with `--directory PATH`; for a system installation under a nondefault prefix, also pass `--prefix PATH`.

### How the module is registered

Speech Dispatcher finds a module in its own module directory by itself, as long as `speechd.conf` lists no module explicitly. The first `AddModule` line there turns that discovery off for every module.

`reloq-speechd-enable`, which the installer runs, takes care of this:

- After a system installation it changes nothing when discovery is in use, and adds `reloq` next to any explicitly listed modules.
- A user installation is outside the system directory, so it has to be listed. The script lists it in your `~/.config/speech-dispatcher/speechd.conf` together with every module discovery would have found, so your other voices stay available.

Its lines are enclosed in `# BEGIN ReLoq C` and `# END ReLoq C`, and the first change keeps a backup named `speechd.conf.reloq.bak`.

### Removing

```sh
sudo ./install.sh --system --uninstall
./install.sh --user --uninstall
```

This removes the installed files and the lines `reloq-speechd-enable` added, and keeps `reloq.conf`.

## Linda add-on

Install `reloq-c-synth-linux-<arch>-<version>.nvda-addon` as you would any NVDA add-on: open it from Linda's add-on store with **Install from external source**, restart Linda, and select **ReLoq C** with **Linda+Control+S**. The [English user guide](../docs/USER-GUIDE.en.md) applies unchanged.

Use the Linux package with Linda: the Windows package carries `eci.dll`, which Linda cannot load. The add-on's update check only offers Linux packages to a Linux installation, and Windows packages to Windows.

## Building from source

You need GCC, GNU Make, Python 3 and, for the module, Speech Dispatcher's development files (`libspeechd-dev` on Debian and Ubuntu, `speech-dispatcher-devel` on Fedora). From the repository root:

```sh
make -C eci -j4 libreloq_eci.so sd_reloq
make -C eci speechd-test                       # the module's protocol test
python3 addon/build_synth.py --platform linux  # the Linda add-on, in dist/
python3 linux/package.py                       # the module archive, in dist/
```

`make -C eci speechd-install` installs the module for every user, and `make -C eci speechd-install-user` for yourself. `make -C eci install-lib` installs the library and its header under `PREFIX`, `/usr/local` by default.

A library built on a recent distribution needs that distribution's C library. Release packages are built on Ubuntu 22.04 so that they also run on older systems.

## Custom pauses

In Linda, open **ReLoq C** in Settings and set **Shorten pauses** to **Custom**.
Type a duration or adjust it with Up and Down. Changes take effect on the next
utterance. Use **Apply** or **OK** to save them.

For Speech Dispatcher, set `PauseMode 3` in `reloq.conf` and specify the pauses
you want to change, for example `PauseComma 200`. The available keys are
`PausePeriod`, `PauseColon`, `PauseExclamation`, `PauseQuestion`, `PauseComma`,
`PauseSemicolon`, `PauseOpenParen`, `PauseCloseParen`, `PauseDash` and `PauseOther`.
Leave entries unset for the original timing. Reload the module after editing.

Both interfaces accept 0 to 5000 ms at ECI speed 50. Durations scale with the
speech rate. ReLoq changes only pauses the engine already makes.

## Repeated symbols and emoji

**Read emoji** is on by default. Disable it in Linda's synthesizer settings
or set `ReadEmoji 0` in `reloq.conf` to skip emoji. If a client sends a spoken
name as plain text, ReLoq will still read that text.

In Speech Dispatcher, leave `ReadPunctuation 0` to keep the current client
and engine behavior. With `ReadPunctuation 1`, set `PunctuationLevel` to
`none` (default), `some`, `most`, `all` or `custom`. For the last option
use a line such as `CustomPunctuation !?…`. In Linda, use the ReLoq C
settings panel. A screen reader may already have converted marks to words.

In the Speech Dispatcher module configuration (reloq.conf), set
`SmartSymbols 1` or `SmartEmoji 1` to count repeated symbols or emoji.
Both default to 0. Reload the module after changing the file. The client
can filter punctuation before it reaches ReLoq. In Linda use the two
checkboxes in the synthesizer settings.


Number reading
--------------

Number reading offers Value, Digits and Automatic. Digits starts at a configurable length of 1 to 20 digits, with 5 as the default. For example, 2026 remains a value and 12345 becomes one two three four five. Automatic recognizes labels such as “order number” and “phone number”. Monetary amounts, decimals, times and dates keep their usual reading. Android retains your existing selection. Other platforms default to Value. Only digits that reach the synthesizer can be processed.
For Speech Dispatcher, set `NumberMode value`, `NumberMode digits` or `NumberMode auto` in reloq.conf. Set `DigitThreshold 5` to read numbers of five or more digits individually in Digits mode.
