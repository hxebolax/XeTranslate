# XeTranslate: offline simultaneous translator for NVDA

Author: Héctor J. Benítez Corredera. License: GPL version 2 or later.
Project page and source code: <https://github.com/hxebolax/XeTranslate>

XeTranslate translates in real time, without an Internet connection, everything NVDA speaks: menus, dialogs, web pages, documents, game messages or any application. Translation is done by a native 64-bit core (XeTranslate.dll) with neural models from eight families running on your own computer, for more than 200 languages. **Your text never leaves your computer.**

Besides speech, it translates the selection, the clipboard, what you type, whole files and folders (also PDFs and images), whole web pages and on-screen text that NVDA cannot read (with Windows text recognition), and it looks up words in offline dictionaries.

## Requirements

* Windows 10 or 11, 64-bit.
* NVDA 2026.1 or 2027.1, 64-bit.
* Disk space for models, depending on the family: Firefox, 10 to 45 MB per model; Argos, about 80 to 100 MB; OPUS-MT and HPLT, about 260 to 300 MB; the multilingual NLLB-200, about 600 MB, SMaLL-100, about 345 MB, and M2M-100, about 470 MB; the OPUS-MT “tiny” and Softcatalà models, about 70 MB. FreeDict dictionaries are downloaded compressed (most under 1 MB; the largest, about 35 MB) and take quite a bit more once installed (English to Spanish, about 20 MB).
* Memory: about 40 MB for each loaded Firefox model; about 100 MB for each OPUS-MT, Argos or HPLT model; about 650 MB for NLLB-200, 500 MB for M2M-100 and 350 MB for SMaLL-100. Unused models are unloaded from memory by themselves after 15 minutes (configurable).
* An Internet connection only to download models and dictionaries.
* For text recognition (OCR): a Windows OCR language installed (Windows Settings, Time & language, Language).

## What it includes

* Simultaneous translation of NVDA speech, without blocking NVDA.
* Eight model families that can be combined:
  * **Firefox Translations** (Mozilla): about 120 models (115 pairs of 59 languages), all paired with English. The fastest and lightest; recommended for simultaneous translation. New languages published by Mozilla appear by themselves when the catalog is updated.
  * **OPUS-MT** (University of Helsinki): about 1000 bilingual models (more than 600 pairs of 104 languages, 81 of them “tiny”, much faster and smaller; many without going through English), plus about 550 **group models** that translate from one language into a whole family (for example English → Romance languages) or from a family into English.
  * **Argos Translate**: 100 pairs of 50 languages, all paired with English.
  * **HPLT** (European High Performance Language Technologies project): about 260 models (101 pairs of 52 languages), many for low-resource languages (Irish, Basque, Maltese...).
  * **NLLB-200** (Meta): a single model for 200 languages, with direct translation between any pair, without going through English. Non-commercial license.
  * **M2M-100** (Meta): a single model for 100 languages, also with direct translation between them. MIT license.
  * **Softcatalà**: 20 models between Catalan and ten other languages (Basque, Dutch, English, French, Galician, German, Italian, Japanese, Occitan and Spanish). MIT license.
  * **SMaLL-100**: a single model for 100 languages, distilled from M2M-100: it is smaller (about 345 MB) and takes less than half the time. It is somewhat less accurate with isolated words. MIT license.

  In total, the catalog has more than 2000 models. These figures come from the December 2026 catalog and change when the providers publish new models.
* Chained routes: if there is no direct model, translation goes through English (for example French → English → Spanish). If a multilingual model is installed, direct translation with it is preferred over chaining two models.
* Automatic language detection, also sentence by sentence in mixed texts, with two optional 176-language detectors: a precise one and a very small one.
* Model manager with checkboxes, filters, batch downloads that can be paused, resumed and cancelled, verification, export and import.
* Translation of the selection and of the clipboard, optionally shown in a dialog next to the original and copied.
* **Translation on demand** of the last thing NVDA said, the navigator object, and the word, line or paragraph at the review cursor, also both ways.
* **Subtitles** of videos and Windows live captions, **watching the clipboard** and an object.
* **Translations corrected** by you, per application, that can be shared in packs.
* **Language assistant** and measurement of the speed of the models.
* **Bilingual mode**: says the original and then the translation, to learn a language or check the translation.
* **Alternatives** for the last translation and **translate again with higher quality**, plus an optional sound when a translation seems doubtful.
* **Text recognition (OCR) and translation** of the navigator object, the window or the whole screen, and a **game mode** that translates new text appearing in the window.
* **Offline bilingual dictionaries** (FreeDict) to look up single words.
* **Translate the whole browse mode page**, keeping headings and lists.
* **History** of the latest translations, with search, and a command to copy the last translation.
* Language filter (never translate some languages, or translate only some) and an option to translate only messages and notifications.
* “Write translated”: type in your language, choose the target language and the translation is pasted into the field where you were (a chat, an email, a form).
* **Translation of whole files** with progress and cancellation, keeping their formatting: EPUB and FB2 books, Word, OpenDocument, RTF, PowerPoint, Excel, web pages, subtitles, localization files (keeping programming variables) and more (67 extensions), with no external programs. Also **PDF** (with text or scanned), **images** with text, **whole folders** and a **comparison** of the original and the translation.
* **Translate a long text**: type, paste or open a text, translate it with progress and save the translation with formatting (Word, OpenDocument, RTF, HTML, EPUB, Markdown or plain text).
* Sounds for each moment (enabling, command layer, downloads, errors, long translation, OCR capture...), all royalty-free (CC0).
* Application and website profiles, a glossary of custom terms (also terms kept inside sentences), list configuration, and exporting and importing the configuration.
* A translation memory per application kept between sessions, and automatic unloading of unused models from memory.
* **Control+H** help on every option.
* Interface and manual in Spanish, English and Turkish, translatable into other languages.

## What's new in version 1.1.8

* **Fixed**: if the automatic check for new versions failed, it was repeated every minute endlessly and could use up the requests GitHub allows for your connection, which all the computers at home share. It now waits between one hour and one day depending on the error, also after restarting NVDA, and respects the time GitHub asks for. Translations and manuals follow the same rule.
* When checking by hand, it explains if GitHub has limited the requests, instead of mentioning a connection problem.

## What's new in version 1.1.7

* **Manual installation, just once**: this version has to be installed by hand, just once: the key that signs the updates changes, and earlier versions do not recognize it. Later ones will come from the updater again. It installs over the previous version and keeps the models and the configuration.

## What's new in version 1.1.6

* **Long texts start much sooner**: NVDA says the first sentence of a paragraph as soon as it is translated and goes on with the others. Also, sentences are translated at once on several processor cores: a paragraph with ten sentences takes less than half the time.
* **No wait when moving down a page**: while NVDA says a line or paragraph in browse mode, the next one is translated.
* **Website profiles**: always translate, never translate or use other languages on a specific website, without affecting other pages (Shift+P in the command layer).
* **Why was it not translated?** (Shift+Q): explains what happened with the last text: it was already in your language, a model is missing, a profile prevents it...
* **Report to get help** (Shift+R or the menu): versions, computer, models, changed options and latest errors, without texts or personal data.
* **Recognized text (OCR) also both ways.** When you turn on both ways, NVDA warns if the model for the way back is missing, and if you ask to translate something already in your language, it reminds you of that option.
* **Fixed**: an already known text could be spoken before an earlier one that was still being translated.

## What's new in version 1.1.5

* **Precise language detector**: far more accurate with single words, buttons and short texts, where the previous one failed most. Download it from the model manager (16 MB; in Provider choose “Language detector”) and it is used from then on; there is nothing to configure. It combines ELD (60 languages) with fastText (176 languages). The small detector is still available, and is used again if you remove the precise one.
* **Downloading and removing several models at once**: you can check installed and not installed models together. Each action applies only to those that allow it, and the confirmation window says which ones are skipped and why.

## What's new in version 1.1.4

* **Use as preferred** works with any model: before, multilingual models (NLLB-200, SMaLL-100 and M2M-100) and OPUS-MT group models gave the error “[2] Unknown language”. Now it asks for which languages you want to use it, and the last preferred model you choose always applies.
* The manager summary says that, when a pair has no direct model, a multilingual one also works.

## What's new in version 1.1.3

* **Translate on demand without turning anything on**: the last thing NVDA said, the navigator object, and the word, line or paragraph at the review cursor (“Translating on demand” section).
* **Two-way translation** and **replacing the selection**: one single command translates what you receive into your language and what you write into the other one, and can replace the selected text with its translation right in the field.
* **Favorite languages**: up to nine language pairs that you choose with a number.
* **Subtitles**: translates those of web videos (YouTube, Netflix, Prime Video, Vimeo...) and Windows 11 live captions, with speech, braille or both.
* **Watching the clipboard** or **an object**: automatically translates what you copy, or the new text that appears in a chat, a log or a game.
* **Corrected translations**: correct a translation for good, in all applications or only in one, and share them in packs. The glossary also accepts terms for a single application.
* **Language assistant**: choose which languages you want to translate from and download what is needed without knowing the models. NVDA can also tell you when the model for a language is missing.
* **New models**: SMaLL-100 (100 languages, lighter and faster than M2M-100, which is kept), Softcatalà (Catalan with ten languages) and the OPUS-MT “tiny” models, several times faster than the normal ones.
* **Measuring the speed** of the models on your computer.
* **Braille**: the translation can stay on the braille display.
* **Reviewing the latest translations** with the number keys and copying them.
* Translations that only change in their numbers are reused instantly, words joined with underscores are separated before translating, and the “Translating...” notice can be a sound or nothing.
* The interface appears in English, instead of Spanish, if there is no translation into NVDA's language.

## What's new in version 1.1.2

* **Turkish**: interface and manual in Turkish, thanks to Umut KORKMAZ.
* **Lock screen**: while Windows is locked nothing is translated or saved (neither in the history nor in the translation memory). Contribution by AAyoubelbakhti.
* **NVDA speech modes**: with speech off or in beeps mode nothing is translated needlessly (and the beep plays on time); in on-demand mode, the commands that speak say the translation instead of staying silent.
* **Translation memory**: changing the options that affect the result (keep the target language, mixed languages, threshold, language filter or assumed language) also clears the copy saved on disk.
* Version 1.1.1 fixed a “*” language appearing in the language lists and the manager not showing NLLB-200 and M2M-100 as variants.

## What's new in version 1.1

* **Three new model families**: HPLT, NLLB-200 and M2M-100, plus the OPUS-MT group models. With NLLB-200 or M2M-100 you translate directly between any pair of their languages, without going through English.
* **Options in tabs**: General, Simultaneous translation, Detection and timing, Sounds, Tools, Engine and memory, Downloads and updates, and Profiles and backup.
* **Bilingual mode**, **alternatives**, **translate again with higher quality** and **doubtful translation alert**.
* **Text recognition (OCR) and translation** of the navigator object, the window or the screen, and **game mode**.
* FreeDict **offline dictionaries**.
* **Translation of the whole browse mode page**.
* Translation **history** and a command to **copy the last translation**.
* **Language filter** and **translate only messages and notifications**.
* **File translation**: PDF (with text or scanned), images, whole folders and a comparison of the original and the translation. In program translation files (.po and others) placeholders, accelerator keys and plural forms are kept.
* **Per-application translation memory** between sessions, and **unloading of unused models from memory**.
* **Glossary**: terms kept inside sentences.
* **Export and import the configuration**, and an option to **remove all traces when uninstalling**.
* **New royalty-free sounds** for each moment; a sound now also plays when leaving the command layer after a command.
* Core updated to CTranslate2 4.9.4, 78 more languages in the language table, and protection of programming placeholders when translating any text.

## Getting started

1. **Assign your keys.** XeTranslate comes with no keys assigned, so it never clashes with NVDA or other add-ons. Go to the NVDA menu, Tools, XeTranslate, “Assign keys (input gestures)” and assign at least “Toggles simultaneous translation” and “XeTranslate command layer”. The “Assigning keys” section explains how. Meanwhile, everything can be done from the menu.
2. **Download your languages.** The first time you start NVDA with XeTranslate the **language assistant** opens (later it is in Tools, XeTranslate). Check with **Space** the languages you want to translate from and press **Download** (Alt+D). You can keep working: NVDA will tell you when it finishes. If you prefer to choose the models yourself, use the Model manager; there it is a good idea to install “Language detection (176 languages)” as well.
3. **Turn translation on** with the key you assigned, or from the Tools menu, XeTranslate, “Toggle simultaneous translation”. You will hear the enabling sound and “Simultaneous translation enabled”.

## Add-on menu

NVDA menu (NVDA+N), Tools, XeTranslate:

* **Toggle simultaneous translation.**
* **Write translated...**: opens the dialog to type a text and paste it translated into the field that had the focus (“Write translated” section).
* **Translate a file...**: translates a whole file into another language (“Translate a file” section).
* **Translate a long text...**: type, paste or open a text, translate it and save it with formatting (“Translate a long text” section).
* **Translation history...** (“History” section).
* **Language assistant...**: choose languages and download what is needed (“Language assistant” section).
* **Model manager...**
* **Offline dictionaries...** (“Offline dictionaries” section).
* **Corrected translations...** (“Corrected translations and packs” section).
* **Measure the speed of the models...** (“Measuring the speed” section).
* **Options...**: opens the XeTranslate category in NVDA settings.
* **Assign keys (input gestures)...**: opens NVDA's Input gestures dialog.
* **Check for updates...**: checks whether there is a new version of the add-on and new translations or manuals (“Updates” section).
* **Report to get help...** (“Troubleshooting” section).
* **Documentation**: this manual.
* **Buy me a coffee if you like my work**: opens the author's donation page in the browser.
* **About XeTranslate...**: version, author, license, components and model licenses.

## Assigning keys

1. Open Tools, XeTranslate, “Assign keys (input gestures)”, or NVDA menu, Preferences, Input gestures.
2. In the **Filter by** field, type “XeTranslate”. The “XeTranslate (simultaneous translator)” category appears.
3. Choose a command, press **Add** and press the key combination you want. Confirm the keyboard layout if NVDA asks.
4. Press **OK** to save.

Suggested combinations, free in a default NVDA (check that no other add-on uses them):

* NVDA+Control+Shift+T to toggle translation.
* NVDA+Control+Shift+X for the command layer.

Available commands (none has a factory key):

* **Toggles simultaneous translation.**
* **XeTranslate command layer**: after pressing it you hear the opening sound; then press a key (list below).
* **Switches to the next installed source language** (includes “Automatic”).
* **Switches to the next installed target language.**
* **Swaps the source and target languages.**
* **Repeats the last original text before translation.**
* **Repeats the last translation.**
* **Translates the selected text.**
* **Translates the clipboard text.**
* **Opens the model manager.**
* **Opens the options.**
* **Reports the translation state**, the languages and the model in use.
* **Changes the translation mode for the current application**: general, always or never.
* **Detects the language of the last original text.**
* **Writes a text in your language and pastes it translated into the focused field.**
* **Translates a whole file (books, documents, subtitles...) into another language.**
* **Opens the dialog to type or paste a long text, translate it and save it with formatting.**
* **Turns bilingual mode on or off.**
* **Copies the last translation to the clipboard.**
* **Shows the translation history.**
* **Shows other possible translations of the last text.**
* **Translates the last text again with higher quality.**
* **Recognizes the text of the navigator object (OCR) and translates it**, and the same **for the current window** and **for the whole screen**.
* **Turns game mode on or off.**
* **Looks up the selected word, or the word at the review cursor, in the offline dictionary.**
* **Translates the whole browse mode page.**
* **Opens the offline dictionaries manager.**
* **Translates the last thing NVDA said**, even if simultaneous translation is off.
* **Translates the navigator object**, **the word**, **the line** and **the paragraph at the review cursor** (four commands).
* **Replaces the text selected in an edit field with its translation.**
* **Chooses a favorite language pair** by its number and **Switches to the next favorite language pair.**
* **Turns two-way translation on or off.**
* **Turns automatic translation of what is copied to the clipboard on or off.**
* **Turns subtitle translation on or off.**
* **Turns watching of the navigator object on or off.**
* **Reviews the latest translations with the number keys.**
* **Corrects the last translation.**
* **Downloads the missing language.**
* **Opens the language assistant.**
* **Turns the persistent translation on the braille display on or off.**
* **Measures the speed of the installed models.**
* **Changes the translation mode for the current website.**
* **Explains why the last text was not translated.**
* **Shows a report to get help.**
* **Shows the keys of the command layer.**

### Command layer

If you assign a key to the layer, you do not need a key for each command. Press the layer key and then:

* **T**: toggle translation.
* **O**: next installed source language. **D**: next installed target language.
* **I**: swap source and target.
* **R**: repeat the last original text. **U**: repeat the last translation.
* **S**: translate the selection. **C**: translate the clipboard.
* **M**: model manager. **A**: options.
* **E**: state, languages and model in use.
* **P**: mode for the current application (general, always translate or never translate).
* **L**: detect the language of the last original text.
* **W**: write translated.
* **F**: translate a file.
* **X**: translate a long text.
* **B**: bilingual mode. **K**: copy the last translation. **Y**: history.
* **N**: alternatives for the last translation. **Q**: translate it again with higher quality.
* **G**: OCR and translation of the navigator object. **V**: of the window. **Z**: of the whole screen. **J**: game mode.
* **1**: look up the word in the dictionary. **2**: translate the whole page. **3**: dictionaries manager.
* **4**: translate the last thing NVDA said. **5**: the navigator object. **6**, **7** and **8**: the word, the line and the paragraph at the review cursor.
* **9**: next favorite language pair. **0**: choose a favorite; then, its number.
* **Shift+S**: replace the selection with its translation. **Shift+I**: two-way translation.
* **Shift+C**: translate what is copied to the clipboard. **Shift+V**: translate subtitles. **Shift+O**: watch the navigator object.
* **Shift+U**: review the latest translations with the number keys. **Shift+E**: correct the last translation.
* **Shift+A**: language assistant. **Shift+D**: download the missing language. **Shift+M**: measure the speed of the models.
* **Shift+P**: mode for the current website. **Shift+Q**: explain why the last text was not translated. **Shift+R**: report to get help.
* **Shift+B**: persistent translation on the braille display.
* **H**: layer help: a window with one key per line, which you can move through with the arrow keys or by list items.

Any other key leaves the layer with the closing sound; pressing the layer key again also closes it.

## Language assistant

The easiest way to get the models you need. It opens by itself the first time, if there are no models, and later from Tools, XeTranslate, “Language assistant...”, with Shift+A in the command layer or with the button in the General tab.

1. **Translate to** (Alt+T): your language.
2. **Which languages do you want to translate from?** (Alt+L): check one or more with Space. Those you already have say “(installed)”.
3. **I prefer models that are** (Alt+P): light and fast (recommended) or of higher quality.
4. **What will be downloaded** (Alt+W) says which models they are and how much space they take. Nothing is downloaded until you press **Download** (Alt+D).

If there is no direct model from a language to yours, the assistant chooses the two that are needed to go through English.

**When a language is missing.** If a text appears in a language that cannot be translated, NVDA says so once per language in each session, with the size of what is missing; Shift+D in the command layer (or the command “Downloads the missing language”) asks and downloads it. In the “Downloads and updates” tab you can choose to be asked directly or not to be notified. There is no notice for very short texts or when the language is doubtful.

## Translating on demand

You do not need to turn on simultaneous translation to use these commands (their key in the layer is in parentheses):

* **The last thing NVDA said** (4): works for anything NVDA reads, including messages that cannot be focused and image descriptions.
* **The navigator object** (5): its name, value and description or, if it has none, the text it contains.
* **The word (6), the line (7) or the paragraph (8)** at the review cursor, without selecting anything.
* **Replace the selection** (Shift+S): in an edit field, replaces the selected text with its translation. Write in your language, select and send. It can be undone with Control+Z. If the selection changes while it is being translated, nothing is touched and the translation stays on the clipboard.

### Both ways

With **Translate both ways the texts I ask for** (Shift+I, or the checkbox in the General tab), what you ask to translate that is already in your language is translated to the **second language**. For example, with Spanish as target and English as second language, the same command translates a message in English into Spanish and what you have written into English. Simultaneous translation does not change. The command that replaces the selection always works this way.

It needs a model from your language to the second one (in the example, from Spanish to English), in addition to the one you already use for reading. If it is missing, NVDA says so when you turn the option on, and you can download it with Shift+D in the command layer. And if you ask to translate a text that is already in your language while the option is off, NVDA reminds you, once per session, that you can turn it on.

### Favorite languages

In Options, “Profiles and backup” tab, **Favorite languages** button, save up to nine pairs. Then **0** and their number sets that pair, and **9** goes to the next one. When you press 0, NVDA says the list.

### Reviewing the latest translations

**Shift+U** opens the review: **1** says the last translation, **2** the one before, and so on up to **0**, the tenth. Pressing the same number twice copies that translation. You can press several numbers in a row; Escape or another key ends it.

## Subtitles, clipboard and watched objects

They are turned on and off with their command and last until you turn them off or close NVDA. The state command (E) says which ones are on. Sentences are said in order; if too many pile up, the oldest are skipped.

### Subtitles

1. Turn on the subtitles in the player of the page (in YouTube, the C key) and go back to the document.
2. Press the layer key and **Shift+V**.

NVDA translates each sentence when it ends, also with automatic subtitles that appear word by word. It works in Chrome, Edge and Firefox while the page has the focus, with the players of YouTube, Netflix, Prime Video, Disney+, Vimeo and those based on video.js, JW Player, Shaka, Plyr and other common ones.

For **any other sound** (a video player, a video call, the radio) use **Windows 11 live captions**: open them with Windows+Control+L. The first time, Windows asks for permission and downloads the audio language. While they are open, Shift+V translates what they transcribe, in any window. If the page shows subtitles, they take priority so that everything is not said twice.

In the “Subtitles and clipboard” tab you can choose the source, whether they are presented with speech, braille or both, how long to wait for a sentence to end and how often they are read. With “Braille only” you can hear the video and read the translation on the braille display.

### Clipboard

**Shift+C** automatically translates everything you copy, with no other command. By default, only in the application where you turned it on. What password managers copy marked as private is not read, nor what XeTranslate itself copies.

### An object

Move the object navigator to a chat, a log or the text area of a game and press **Shift+O**. From then on, each new line that appears in it is translated, even if you are in another window. Shift+O again ends it.

## Corrected translations and packs

When you do not like a translation, press **Shift+E** in the command layer: the dialog opens with the last text and its translation. Write the correct one and press **Save correction** (Alt+S). From then on it will always be said that way.

* The correction is only valid in the application written in **Only in the application**; leave it empty to make it valid in all.
* If the text has numbers, it also works with others: when you correct “3 lives left”, “7 lives left” is corrected too. The numbers 0 and 1 are not generalized, because they change the plural.
* Corrections are saved apart from the translation memory: they are not lost when you change models or options.
* In **Show** (Alt+W) you can choose the remembered translations of each application, to review them and correct the ones you want.
* **Delete** in the list removes a correction.

**Export pack** saves your corrections and custom terms in a file, those of one application or all of them, to give them to someone else: for example, the careful translation of a game. **Import pack** adds them to yours; when they match, the imported ones win.

## Measuring the speed

Tools, XeTranslate, “Measure the speed of the models...” (or Shift+M) measures how long each installed model takes with sentences like those NVDA says, and tells you whether it is ideal, good or slow for simultaneous speech. Do not use the computer while it measures. The result can be copied.

## Translating the selection and the clipboard

With the commands “Translates the selected text” (letter S in the layer) and “Translates the clipboard text” (letter C), XeTranslate says “Translating...” and then the translation. If the text is long and takes a while, a soft sound repeats until it finishes (it can be turned off in the options). These translations use the source and target languages from the options.

In Options, “Tools” tab, you can also choose:

* **Show the translation of the selection** and **of the clipboard in a dialog**: instead of only speaking it, a dialog opens with the **original text** and the **translation** in read-only fields you can move through with the arrow keys. It also has **Target language** and **Translate again** to translate the original into another language, **Copy translation**, **Copy original** and **Close** (or Escape).
* **Also copy the translation to the clipboard**: puts the translation on the clipboard, ready to paste wherever you want.

## Write translated

To write in a language you do not master, for example in an English chat:

1. Move to the field where you want to write (the chat message box, an email, a form).
2. Press the key you assigned to “Writes a text in your language and pastes it translated into the focused field”, the letter W in the layer, or use Tools, XeTranslate, “Write translated...”.
3. In **Text you want to write**, type in your language. Enter adds a new line.
4. Check the **Source language** (Automatic detects it) and choose the **Target language**. It is remembered for next time; the first time English is suggested if it is installed.
5. If you want to check the translation before sending it, press **Show translation**: it appears in **Translation preview** and NVDA reads it.
6. Press **OK (translate and paste)** or Control+Enter. The dialog closes, the focus goes back to the field and the translation is pasted into it. Then you only need to send it.

Details:

* To paste, XeTranslate uses the clipboard and Control+V, as you would. With the option “Restore the clipboard after pasting a written text” (on by default), it then puts back what the clipboard held before, if it was text.
* If the focus was not in a text field, or it cannot go back to it, nothing is pasted: the translation stays on the clipboard and NVDA tells you.
* This feature always translates what you wrote, even if it seems to be in the target language already.
* It needs a model from the language you write in to the target language: direct (for example, Spanish → English), through English, or a multilingual model (NLLB-200, SMaLL-100 or M2M-100) that has both languages.

## Translate a file

Translates a whole file into another language and creates a new file of the same format, keeping its structure and formatting: styles, headings, tables, images, subtitle timings, localization keys... The original is never modified.

1. Open Tools, XeTranslate, “Translate a file...”, or use the letter F in the layer or the key you assigned.
2. In **What to translate** (Alt+H) choose “One file” or “All the files of a folder”.
3. In **File or folder you want to translate**, type the path or press **Browse** (Alt+W).
4. Choose the **Source language** (“Automatic” detects it with a sample of the whole document) and the **Target language**. They are remembered for next time.
5. **Save the translation in** suggests the same name with the language in brackets, next to the original, for example “novel (en).epub” (with a folder, “Folder (en)”). You can change it with **Change destination** (Alt+N).
6. If you want to review the translation sentence by sentence, check **Also create a comparison of the original and the translation** (Alt+P): “novel (en) (comparación).html” is also saved, a table with each original fragment next to its translation, which you can move through with the NVDA table commands (Control+Alt+arrows).
7. Press **Translate** (Alt+R).

While translating:

* The **Progress** bar and the **Status** field tell the percentage, how many fragments are done and roughly how long is left.
* **Cancel the translation** (Alt+C) stops it at once. No half-written file is saved.
* You can close the dialog and keep working, even with simultaneous translation in another window: NVDA tells you when it finishes. Reopening the dialog shows the progress. The state command (letter E) also reports it.
* When it finishes, **Open the translated file** (Alt+E; with a folder, **Open the translated folder**) and **Open the folder** (Alt+L) take you to the result.

With a folder, all the supported files of the folder and its subfolders are translated one after another, with the same structure in the target folder; the status says which file is being translated (“File 3 of 12”) and at the end, how many were translated and which ones failed.

Repeated fragments (very common in subtitles and spreadsheets) are translated only once. As a reference, on an i9-12900K processor a book of about 250 pages takes about 5 minutes, and a 60,000-character story about 14 seconds.

### Supported formats

All of them with no external programs (the **Supported formats** button lists them):

* Books: EPUB (.epub) and FictionBook (.fb2).
* Documents: Word (.docx, .docm, .dotx, .dotm), OpenDocument (.odt, .ott and the flat .fodt, .fods, .fodp), RTF (.rtf), text (.txt, .text, .nfo), Markdown (.md, .markdown) and PDF (.pdf).
* Images with text (.png, .jpg, .jpeg, .bmp, .gif, .tif, .tiff), with Windows text recognition.
* Presentations and spreadsheets: PowerPoint (.pptx, .pptm, .ppsx, .potx), Excel (.xlsx, .xlsm, .xltx), OpenDocument (.ods, .odp), CSV (.csv) and TSV (.tsv, .tab).
* Web: HTML (.html, .htm, .xhtml, .xht, .shtml), SVG (.svg) and XML (.xml, for example Android strings.xml).
* Subtitles and lyrics: SubRip (.srt), WebVTT (.vtt), YouTube (.sbv), ASS/SSA (.ass, .ssa), MicroDVD (.sub) and LRC (.lrc).
* Localization: gettext (.po, .pot), XLIFF (.xliff, .xlf), Qt Linguist (.ts), .NET (.resx), Java (.properties), Apple (.strings), JSON (.json) and YAML (.yaml, .yml).

What is translated in each case:

* EPUB: all chapters, the table of contents and the book title; the book language becomes the target language. Images, styles and fonts are not touched.
* Word, PowerPoint, OpenDocument and RTF: each whole paragraph (even with bold parts or links), headers, footers, notes and comments. Paragraph styles are kept; if a paragraph mixed formats, the translation takes the formatting of the start of the paragraph.
* Excel and OpenDocument spreadsheets: text cells; numbers and formulas are not touched.
* HTML: the visible text, the title and image alternative texts; scripts, styles and code blocks are not touched.
* Subtitles: the text of each whole subtitle, split into the same number of lines; timings and styles are not touched.
* Localization: texts meant for people (PO msgstr, XLIFF target, JSON or YAML values...), never keys or identifiers.

* PDF: the text of each page, joined into paragraphs. A PDF cannot be rewritten keeping its layout, so the translation is saved as a new document, one section per page: HTML by default, or Word, OpenDocument, RTF, EPUB, Markdown or text if you change the extension in “Save the translation in”. Scanned PDFs (without text, with pages as JPEG images) are read with Windows text recognition; password-protected PDFs cannot be read.
* Images: their text is recognized with Windows OCR and the translation is saved as a new document, like PDFs.

Old Word documents (.doc) are not supported: convert them first to DOCX, ODT, RTF or text with your word processor.

### Program translation files (.po and others)

When translating localization files, everything that comes from programming and must not be translated is kept:

* Format placeholders: `%s`, `%d`, `%1$s`, `%(name)s` (also with spaces, like `%(number of participants)s`), `{0}`, `{name}`, `{0:.2f}`, `${variable}`, tags like `<b>`, entities like `&amp;`, web addresses and paths. The core sets them aside before translating and puts them back in place afterwards; if the model lost one, the text is translated in pieces so none is lost.
* Accelerator keys: the “&” of Windows, wx and Qt (also in the middle of a word, like “con&tent”) and the GTK “_” at the start of a word. They are removed before translating and put back in the translation, on the same letter if it appears (so letters are not repeated in a dialog) or, if not, on the first letter.
* Keyboard shortcuts after a tab (“&Open...\tCtrl+O”), leading and trailing line breaks, “msgctxt”, comments, flags (“#, c-format”) and obsolete entries (“#~”) are not touched.
* Plural forms are adapted to the target language: the “Plural-Forms” header and the number of “msgstr[n]” (three in Russian or Polish, one in Japanese or Chinese...). The header then states the new language and “charset=UTF-8”.

It has been checked with real files (NVDA, GNOME Calculator, Gajim and XeTranslate itself, more than 7000 messages): all of them pass the gettext `msgfmt --check` check with no errors and without losing any placeholder or accelerator. The quality of the translation depends on the model: review it before publishing it, and use the glossary for terms that must always be translated the same way.

## Translate a long text

To translate a text of any length and save it as a document:

1. Open Tools, XeTranslate, “Translate a long text...”, or use the letter X in the layer.
2. Type or paste the text in **Original text**, or load it from a file with **Open file** (Alt+F), which accepts all the formats above.
3. Choose **Source language** and **Target language** and press **Translate** (Alt+R). The progress bar and the status tell how far it has got; if it takes a while, the sound plays. **Cancel the translation** (Alt+C) stops it.
4. The translation appears in **Translated text**, where you can check and correct it.
5. **Save the translation** (Alt+V) creates a new document. In the file type of the save dialog choose the format: text, Word, OpenDocument, RTF, HTML, EPUB or Markdown.

There are also **Copy translation** (Alt+Y) and **Swap languages** (Alt+W), which also swaps both texts.

Each line is translated separately and blank lines are kept. When saving with formatting, lines starting with “#”, “##” or “###” become headings of that level and lines starting with “- ” or “* ” become list items.

## One long translation at a time

The translations you request (file, folder, long text, selection, clipboard, write translated, translate again, alternatives, OCR and whole page) run one at a time. If you request another while one is running, NVDA says “Wait: a translation is already in progress” and which one; when it finishes, you can request the next one.

This way part of the translator is always free for simultaneous speech translation, which keeps working normally in any window while a file is being translated. Measured with a 468,000-character document: during its whole translation, simultaneous speech took 51 milliseconds per sentence on average and 86 at most. If you lower “Simultaneous translations” to 1 in the “Engine and memory” tab, speech may be delayed while a file is being translated; 2 is recommended.

## Updates

XeTranslate keeps itself up to date in two ways, both configurable in Options, “Downloads and updates” tab.

### New versions of the add-on

* With **Check for add-on updates automatically** enabled (it is by default), XeTranslate checks GitHub a few seconds after NVDA starts and then once a day for a new version. If there is no connection or nothing new, it says nothing.
* If the automatic check fails, it is repeated after one hour, and later each time if it keeps failing, up to one day. If GitHub limits the requests from your connection, it waits as long as GitHub says, and if the published version does not pass the signature check, one day. Checking by hand always works, without waiting.
* You can also check whenever you want with Tools, XeTranslate, **Check for updates...**, which always reports the result.
* If there is a new version, a window opens with the new and installed **version**, the download size and the **What's new** of that version in your language, which you can read with the arrow keys. Its buttons:
  * **Download and install** (Alt+D): downloads the version, checks that it is authentic and complete, installs it and offers to restart NVDA. Models and settings are kept.
  * **Remind me later** (Alt+R or Escape): does not install now; you will be told again at the next check.
  * **Skip this version** (Alt+S): does not tell you about that version again (you can install it later with Check for updates).
* Security: every published version includes a manifest digitally signed by the author (3072-bit RSA). XeTranslate only installs a package if the signature is valid, its size and SHA-256 match the signed ones, and it really is XeTranslate in the announced version. An altered or replaced package is not installed. Everything goes over HTTPS.

### Translations and manuals

With **Update languages and documentation automatically** enabled (it is by default), XeTranslate downloads, at most once a day, new or corrected interface translations and manuals as soon as they are published in the repository, without waiting for a new version of the add-on. For example, if someone translates XeTranslate into another language, you will get it without reinstalling anything. When they are updated, NVDA tells you and the changes appear after restarting NVDA.

It uses the author's Actualizador-Recursos-NVDA system: <https://github.com/hxebolax/Actualizador-Recursos-NVDA>. To translate XeTranslate into another language, see the “Interface language” section.

If you disable **Allow an Internet connection to download models and dictionaries**, XeTranslate does not check for updates either.

## Bilingual mode, alternatives and doubtful translations

* **Bilingual mode** (letter B in the layer, or the checkbox in the “Simultaneous translation” tab): NVDA first says the original text and then its translation. If the source language is fixed, each part is spoken with the voice of its language.
* **Alternatives** (letter N): opens a window with several possible translations of the last translated text, from most to least likely, with their confidence (the best, high, medium, low). **Enter** or **Copy the chosen one** copies it to the clipboard.
* **Translate again with higher quality** (letter Q): translates the last text again exploring more possibilities (slower) and says the result.
* **Doubtful translation alert** (“Sounds” tab, off by default): a short sound plays when the model has little confidence in its translation, for example with meaningless text or a wrongly detected language. The threshold is tuned for each model family by measuring correct and meaningless sentences, so it does not sound with normal translations.

## Text recognition (OCR) and game mode

To translate what NVDA cannot read as text (images, games, inaccessible programs, videos with text):

* **G**: recognizes and translates the navigator object. **V**: the current window. **Z**: the whole screen. A capture sound plays and then NVDA says the translation (or shows it in a dialog if you enabled “Show the translation of the selection and of recognized text in a dialog”). It also works with the screen curtain on.
* **J**: **game mode**. It reads the window every short while (1.5 seconds by default, configurable) and translates only the new text that appears, for example the dialogues of a game. Press J again to turn it off.

With **Translate both ways** on, G, V and Z translate into the second language the text that is already in the target one. Game mode does not: it only translates into your language.

Windows text recognition is used, offline. In the “Tools” tab, **Text recognition (OCR) language** lets you choose the language; by default, the source language if it is installed in Windows and, if not, the one configured in NVDA.

## Offline dictionaries

To look up a single word with its meanings, offline:

1. Open Tools, XeTranslate, “Offline dictionaries...” (or letter 3 in the layer).
2. Press **Update the catalog** (Alt+C) the first time: it downloads the list of dictionaries (about 350) from freedict.org.
3. In **Show** (Alt+W) choose “My languages”, “Installed” or “All”, and in **Search language** (Alt+L) filter by name or code.
4. Choose a dictionary and press **Download** (Alt+N) or Enter. Its SHA-512 sum is checked before installing it. **Remove** (Alt+R) deletes it.

Then select a word, or place the review cursor on it, and press the letter **1** in the layer: a window opens with its translations and meanings. The dictionary from the source language to the target language of the options is used (with automatic source, the language of the word is detected). FreeDict dictionaries have their own free licenses, usually GPL; each one's license is kept in its folder.

## Translate the whole page

In a web browser or a document in browse mode, the letter **2** in the layer translates the whole page and shows it in an NVDA window, keeping headings (with their level) and lists, so you can read it with the usual quick navigation keys (H for headings, L for lists...). If the page is huge, save it and use “Translate a file”.

## History

The letter **Y** in the layer (or Tools, XeTranslate, “Translation history...”) shows the latest translations, simultaneous and requested, from most recent to oldest, with the original, the application, the time and whether it was doubtful. **Search the history** (Alt+S) filters as you type; **Enter** or **Copy translation** (Alt+C) copies the translation; there are also **Copy original**, **Copy all** and **Clear history**. The history is only kept in memory (how many entries, in the “Tools” tab; 0 turns it off). The letter **K** copies the last translation directly.

## Control+H help

In any add-on window (the options and their tabs, model manager, profiles, glossary, list configuration, translate a file, long text, write translated, translation result, history, alternatives, dictionaries, language assistant, corrected translations, favorite languages, speed of the models and the new version window), **Control+H** says the name of the focused control, what it is for, what changes if you modify it and which value is recommended.

## Add-on lists

All lists (models, downloads, glossary, history, alternatives, dictionaries) work the same way:

* **Up and down arrows**: change row.
* **Left and right arrows**: read the previous or next column of the current row.
* **Control+1 to Control+9**: read that column directly.
* **Space**: check or uncheck the checkbox (in the model list). Space never opens anything.
* **Control+A** checks all and **Control+Shift+A** unchecks all.
* **Enter**: main action (in Models, the information; in Downloads, the error explanation; in the history and the alternatives, copy; in Dictionaries, download or remove).
* **Applications key** or Shift+F10 in Downloads: menu with the possible actions.

What is said when moving through columns, and which columns the manager shows and in what order, is chosen in Options, “Configure lists and columns”.

## Model manager

A non-modal window: you can close it and downloads continue.

### Filters

* **Source** (Alt+S) and **Target** (Alt+T): model languages. When opening, the target is the configured one.
* **Provider** (Alt+P): All, Firefox, OPUS-MT, Softcatalà, Argos, HPLT, NLLB-200, SMaLL-100, M2M-100 or the language detector. The multilingual ones (NLLB-200, SMaLL-100, M2M-100 and the OPUS-MT group models) appear with all their languages in the source and target filters.
* **Show** (Alt+W): “Recommended and installed” (the best option per pair and provider; OPUS-MT group models are not recommended), installed only, available only or all compatible (includes large, slower variants and the group models).
* **Search** (Alt+R): filters as you type by language name or identifier.

### Model list

* **Models** (Alt+L), with configurable columns: language pair, provider, version, download size, state and chrF quality (only OPUS-MT publishes it).
* States: “Installed”, “Available”, “Queued”, “Downloading 45 %”, “Verifying”, “Extracting”, “Converting”, “Testing”, “Activating” and “Not compatible”, with the reason.
* **Summary area** (Alt+Y): how many models there are and how many are checked; whether the filtered pair needs two chained models; catalog date.

### Buttons

* **Download checked** (Alt+K): downloads and installs the checked models, or the focused one if nothing is checked. It first tells you the total size and warns you if disk space may run out. It skips, and says so, those already installed, those being downloaded and the incompatible ones.
* **Remove checked** (Alt+D): deletes the checked installed models from the disk, or the focused one if nothing is checked, with confirmation. Checked models that are not installed are skipped and stay checked. If another program has a file open, the model is no longer used and is fully deleted when NVDA restarts.
* **Cancel downloads** (Alt+C): stops all downloads in progress (they can be resumed later).
* **Refresh catalog** (Alt+G): checks what Firefox, OPUS-MT, Argos, HPLT and Softcatalà offer (NLLB-200, SMaLL-100 and M2M-100 are included in the add-on, with their files pinned by SHA-256 sum).
* **Information** (Alt+I or Enter): model details, license and attribution.
* **Use as preferred** (Alt+F): fixes the model for its pair when there are several. For a multilingual model it asks when to use it: only for the pair chosen in the filters, from any language to the target one, for all languages, or only when there is no other direct model, which is the default. If there are several preferred models, the last one you chose applies. To translate directly a pair without its own model (for example, Chinese → Spanish), having it installed is enough.
* **Verify** (Alt+V): checks the files with SHA-256 checksums.
* **Export** (Alt+X) and **Import** (Alt+M): “.xtmodel” packages to install on computers without Internet.
* **Close** (Alt+O or Escape).

### Downloads and tasks

The **Downloads and tasks** list (Alt+A) shows all downloads and installations: in progress, queued, paused, failed and completed, with their progress, speed and remaining time. Only the actions valid for the focused download are enabled:

* **Pause** (Alt+U): stops the download keeping what has been downloaded.
* **Resume** (Alt+E): continues a paused, cancelled or failed download from where it stopped; if the server does not allow it, it starts again. For Firefox models, files that are already complete and verified are not downloaded again.
* **Error explanation** (Alt+N or Enter): explains what went wrong (no connection, Internet disabled, not enough space, damaged file, resource withdrawn...) and what to do.
* **Clear history** (Alt+H): removes completed, failed or cancelled, paused, or all finished entries. It does not delete installed models.

Below you can see the free disk space and how much the models use. NVDA announces when each download finishes even if the manager is closed (this can be changed in the “Downloads and updates” tab).

## Options

NVDA menu, Preferences, Settings, “XeTranslate (translator)” category. The options are ordered in tabs: from the tab list, the left and right arrows change the tab, and from any control of the panel, **Control+Page Down** and **Control+Page Up** (Control+Tab still changes the category, as everywhere in NVDA). Every option has Control+H help.

### General tab

* **Source language**: “Automatic (detect)” or a fixed language. With a fixed language, text that is clearly already in the target language is kept.
* **Target language**: by default, the NVDA interface language.
* **If the language is not detected, assume**: for very short or ambiguous texts. By default the original is kept.
* **Enable translation when NVDA starts.**
* **Allow an Internet connection to download models and dictionaries**: if turned off, XeTranslate does not use the network at all.
* **Translate both ways the texts I ask for** and **Second language**: see “Both ways”.
* **Language assistant**, **Model manager** and **Offline dictionaries** buttons.

### Simultaneous translation tab

* **Detect mixed languages sentence by sentence.**
* **Keep text that is already in the target language.**
* **Do not translate NVDA roles and states already spoken in its language** (“button”, “checked”...).
* **Switch the voice to the target language.**
* **Translate say all.**
* **Start speaking with the first sentence of long texts** (on): it does not wait for the whole paragraph. It does not apply with bilingual mode or the language filter.
* **Translate the next line in advance in browse mode** (on): when moving with the arrows by lines or paragraphs.
* **Show the translation in braille** (off: braille keeps the original).
* **Keep the translation on the braille display until I move** (off): the translation stays on the braille display instead of disappearing after a few seconds. It needs the previous option and messages turned on in NVDA's braille settings. It also works with speech off.
* **Separate words joined with underscores before translating** (on): “save_file” is translated as “save file”. Paths, addresses and e-mails are left alone.
* **Bilingual mode**: say the original and then the translation.
* **Translate only messages and notifications**: translates NVDA and application alerts and Windows notifications, and leaves navigation through menus, buttons and documents in its own language.
* **Language filter** and **Filter languages**: translate all, never translate the checked languages (for example, one you understand) or translate only the checked ones. It applies to simultaneous speech and to the whole page.

### Detection and timing tab

* **Detection confidence threshold** (45 recommended).
* **Minimum letters to translate a text** (2 recommended).
* **Maximum wait time for a translation**: if exceeded, the original is read (2500 ms recommended).
* **Synchronous wait**: 0 (recommended) means NVDA never stops to wait for a translation.

### Sounds tab

* **Sounds when turning on and off and in the command layer**: also when downloads and long translations finish, on errors and when capturing the screen for OCR.
* **Play a sound while a long text is being translated**: if it takes a while, a soft sound plays until it finishes. Simultaneous speech translation never uses it.
* **Sound alert when a translation seems doubtful** (off by default).
* **When a requested translation starts**: say “Translating...”, only a sound, or nothing.

### Tools tab

* **Show the translation of the selection and of recognized text in a dialog** and **of the clipboard** (off by default).
* **Also copy the translation to the clipboard** (off by default).
* **Restore the clipboard after pasting a written text** (on, recommended).
* **Number of translation alternatives** (4).
* **Translations kept in the history** (100; 0 turns it off).
* **Text recognition (OCR) language** and **Game mode interval** (1500 milliseconds).

### Subtitles and clipboard tab

* **Subtitles to translate**: those of the video on the page or, if there are none, Windows live captions; only the former or only the latter.
* **Present the subtitles with**: speech and braille, speech only or braille only.
* **Also say those that are already in the target language** (off).
* **Wait until the subtitle stops changing** (900 milliseconds) and **Read the subtitles every** (400 milliseconds).
* **Translate what is copied to the clipboard in**: the application where it is turned on or all of them.

### Engine and memory tab

* **Beam size** (1 recommended: the fastest and allows instant cancellation).
* **Threads per model** (1) and **Simultaneous translations** (2).
* **Sentences of a text at once** (0 = depending on the computer): how many sentences of a paragraph are translated at the same time. 1 translates them one by one. It makes a difference with Firefox models.
* **Models loaded at once** (2): more models switch language without waiting but use more memory.
* **Translation cache entries** (4000; 0 disables it).
* **Keep the translations of each application between sessions** (on): menus and buttons already translated are said translated instantly also after restarting NVDA. It is cleared by itself when the model, the family or the glossary changes.
* **Reuse translations that only change in their numbers** (on): after translating “3 new messages”, “7 new messages” is said instantly. It does not apply to languages whose plural depends on the figure, such as Russian or Polish.
* **Unload unused models from memory after** (15 minutes; 0 = never): frees the memory of models that are not used; they load again by themselves when needed.
* **Allow pivot routes**: chain two models when there is no direct one.
* **Preferred family when there are several**: Firefox (recommended), OPUS-MT, Softcatalà, Argos or HPLT. The multilingual ones are only used when there is no other model; among them, first NLLB-200, then SMaLL-100 and then M2M-100.
* **Measure the speed of the models** button.

### Downloads and updates tab

* **Simultaneous downloads** (2).
* **Download notifications**: none, when finished or failed, or also every 25 %.
* **When the model for a language is missing**: do not notify, say it once per language (default) or ask whether to download it.
* **Check for add-on updates automatically** and **Update languages and documentation automatically**: see the “Updates” section.

### Profiles and backup tab

* **Per-application profiles**, **Custom terms (glossary)**, **Configure lists and columns**, **Export the configuration** and **Import the configuration** buttons. Export saves all the options, profiles, preferred models, the glossary and the corrected translations (not the models) to a JSON file, to keep a copy or take them to another computer; when importing, options that do not exist or are not valid are ignored.
* **Corrected translations and packs** and **Favorite languages** buttons.
* **Remove all traces of XeTranslate when uninstalling it** (off by default): if it is checked when you remove the add-on from the Add-on Store, after restarting NVDA nothing of XeTranslate is left: its section of the NVDA configuration (nvda.ini and the configuration profiles), the keys you assigned to it in Input gestures, and the “xeTranslate” folder of the NVDA user configuration with the models, dictionaries, translation memory and glossary. If it is unchecked, all of that is kept so a later reinstall finds everything as it was.

### Application and website profiles

For each application (by the name of its NVDA module, for example “firefox” or “winword”): translate following the general setting, always or never, with its own source and target languages. **Add application** suggests the last application used. It can also be changed on the fly with the command “Changes the translation mode for the current application” (letter P in the layer).

For a **website**, use **Add website** and type its address, for example “bbc.com” (the one of the page you were on is suggested), or the command “Changes the translation mode for the current website” (Shift+P) inside the page. It also applies to its subdomains (“news.bbc.com”), unless they have their own profile. The website profile has priority over the browser's. Only the name of the website is stored, never the page.

### Custom terms (glossary)

Translations that take priority:

* **Replace the whole text before translating**: when the whole fragment matches (for example, the “Home” button will be said as “Inicio”).
* **Correct words in the translation**: changes a word inside any translation.
* **Keep the term inside sentences**: protects a word or name while translating (for example, the name of a program or a brand) and writes it the way you say, without spoiling the rest of the sentence.

Each entry states the source language (or “Any”), the target language and whether it matches case. **Import** accepts JSON or tab-separated text (source, target, original, translation). With **Only in the application**, the term is only valid in it; empty, in all.

### Configure lists and columns

* What is said when reading a cell: row number, column name and content (if all three are off, the content is still read).
* Model manager columns: check them to show them and order them with **Move up** and **Move down**. **Reset** restores the factory values.

## How simultaneous translation works

When NVDA is about to speak, XeTranslate receives the text before the synthesizer. If the translation is already in memory, it is spoken instantly. Otherwise the original speech is postponed for a few milliseconds while the DLL translates in the background, and then the translation is spoken in the same order, with all pauses, pitch changes and say all indexes. A long paragraph starts being spoken with the first sentence that is ready. Pressing Control, moving the focus or any other speech cancellation discards what is pending: a cancelled message never comes back. If something fails or takes too long, the original is read once.

Password fields, character-by-character spelling, NVDA's own interface and its add-ons, anything on the secure desktop and anything while Windows is locked (lock screen) are never translated.

With NVDA speech off or in beeps mode nothing is translated, because NVDA would not say it, unless “Show the translation in braille” is on: then the translation is shown on the braille display. In the on-demand speech mode, NVDA only speaks with the commands that ask for it (for example, reporting the title); then XeTranslate waits for the translation for at most a second and a half and, if it does not arrive in time, the original is said. The XeTranslate commands that only serve to say something (status, repeat the original or the translation, detect the language and copy the last translation) also speak in that mode.

## Where data is stored

Models, the catalog, the glossary, the corrected translations (“correcciones.json”), the dictionaries and the per-application translation memory (“cache” subfolder) are stored in the NVDA configuration folder, “xeTranslate” subfolder (in a portable copy, inside its configuration folder). They are kept when the add-on is updated. When uninstalling, that folder is kept, unless you checked “Remove all traces of XeTranslate when uninstalling it” in the “Profiles and backup” tab: then the folder, the configuration and the gestures of the add-on are also deleted.

## Interface language

The add-on follows the NVDA language: Spanish, English or Turkish (translation by Umut KORKMAZ). If there is no translation into NVDA's language, it appears in English (in Spanish if NVDA is in Catalan, Galician, Basque, Aragonese or Asturian). To translate it into another language, use the `xeTranslate.pot` template from the repository with Poedit (see docs/Traducciones.md in the project).

## Privacy

* Translation and detection are completely local.
* Only “Refresh catalog”, downloads and updates connect to the providers' official servers (Mozilla, University of Helsinki, Argos, Hugging Face for HPLT, Softcatalà, NLLB-200, SMaLL-100, M2M-100 and the OPUS-MT “tiny” models, FreeDict, GitHub, Facebook for fastText and PyPI, files.pythonhosted.org, for the precise detector), always over HTTPS and never with your text. Files are checked with SHA-256 sums (SHA-512 for FreeDict).
* Text recognition uses Windows OCR, also offline.
* The history only lives in memory. The per-application translation memory is saved on your computer (it can be turned off in “Engine and memory”); it never leaves it.

## Licenses

XeTranslate is free software: Copyright (C) 2026 Héctor J. Benítez Corredera, under the GNU GPL version 2 or later (the same license family as NVDA). Third-party components and their licenses are in AVISOS_TERCEROS.txt and in “About XeTranslate”.

Models are not included; they are downloaded from their authors:

* Firefox Translations (Mozilla): MPL 2.0.
* OPUS-MT (Helsinki-NLP, Tatoeba Challenge): CC-BY 4.0. Cite: Tiedemann and Thottingal, “OPUS-MT — Building open translation services for the World”, EAMT 2020.
* Argos Translate: license and attribution in each package README (Information button).
* HPLT: CC-BY 4.0 (HPLT project, funded by the European Union).
* NLLB-200 (Meta): CC-BY-NC 4.0, non-commercial use only.
* M2M-100 (Meta): MIT.
* OPUS-MT “tiny” from Hugging Face: CC-BY 4.0 or Apache-2.0, depending on the model.
* Softcatalà: MIT (the data they were trained with have their own licenses, cited in their project).
* SMaLL-100 (Alireza Mohammadshahi and others, based on Meta's M2M-100): MIT.
* FreeDict dictionaries: each with its own free license (usually GPL), kept in its folder.
* fastText lid.176: CC BY-SA 3.0 (Facebook AI Research).
* ELD detector: Apache 2.0 (Nito T.M.).

The new sounds come from OpenGameArt under the CC0 license (public domain); details are in the “sonidos” folder, CREDITOS.txt file.

## Troubleshooting

* **Nothing happens when pressing a key**: the add-on has no keys; assign them in Input gestures (“Assigning keys” section) or use the menu.
* **Nothing is translated**: with the state command (letter E in the layer) check that translation is on and that there is a model for your languages. With automatic source and very short texts, install the precise detector or choose a language in “If the language is not detected, assume”.
* **A specific text is not translated**: right after hearing it, press **Shift+Q** in the command layer. NVDA says the reason or, if it is translated, the languages and the model.
* **You need help**: **Shift+R** in the layer, or “Report to get help” in the menu, shows a text with the versions, the computer, the installed models, the changed options and the latest errors. It does not contain what you have read or translated, web addresses, or names of websites or folders. Read it and use **Copy to clipboard**; XeTranslate does not send it anywhere.
* **Translating says “Wait: a translation is already in progress”**: finish or cancel the previous translation (in Translate a file or Translate a long text) and try again. The status command (letter E) says which one is running.
* **A file cannot be translated**: check that its format is in the list of supported formats and that the file is not damaged or locked by another program. For .doc, convert it first. A password-protected PDF cannot be read.
* **OCR says it is not available**: install a language with text recognition in Windows (Settings, Time & language, Language, language options).
* **Letter 1 says there is no dictionary**: install the one for your languages in “Offline dictionaries”. With automatic source, the word may be detected as another language: choose a fixed source language or select more text.
* **Write translated pastes nothing**: check that the focus was in a text field before opening the dialog. If it was not, the translation stays on the clipboard and you can paste it with Control+V.
* **A model shows as “Not compatible”**: it uses an architecture the core does not support. Choose another model for the pair or a multilingual model. The OPUS-MT “tiny” models, which used to show this way, work since version 1.1.3.
* **Subtitles are not translated**: check that they are turned on in the player, that the focus is on the page and that there is a model for their language. In applications that are not a browser use Windows live captions (Windows+Control+L).
* **The translation does not appear on the braille display**: turn on “Show the translation in braille” and, in NVDA's braille settings, “Show messages”.
* **A translation is always said wrong**: correct it with Shift+E in the command layer.
* **A download fails**: move to it, press Error explanation and follow the advice; Resume is usually enough.
* **NVDA is slow or uses a lot of memory**: use Firefox models, reduce “Models loaded at once”, avoid the “big” variants and keep NLLB-200, SMaLL-100 and M2M-100 for pairs that have no other model (each one takes about 350 to 650 MB of memory). The “Unload unused models from memory” option frees the memory when they are not used.
* **The first sentence takes a while after some time without translating**: the model had been unloaded from memory because it was not used; it loads again by itself. You can set it to 0 in “Engine and memory” to keep it always loaded.
* **If NVDA stopped responding**: restart it without add-ons (Exit menu, “Restart with add-ons disabled”, or hold Shift while starting NVDA) and disable XeTranslate in the add-on store.
