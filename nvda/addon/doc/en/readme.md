# XeTranslate: offline simultaneous translator for NVDA

Author: Héctor J. Benítez Corredera. License: GPL version 2 or later.
Project page and source code: <https://github.com/hxebolax/XeTranslate>

XeTranslate translates in real time, without an Internet connection, everything NVDA speaks: menus, dialogs, web pages, documents, game messages or any application. Translation is done by a native 64-bit core (XeTranslate.dll) with neural models running on your own computer. **Your text never leaves your computer.**

## Requirements

* Windows 10 or 11, 64-bit.
* NVDA 2026.1 or 2027.1, 64-bit.
* Disk space for models: between 22 and 300 MB per model depending on the family (Firefox models take about 35 MB).
* Memory: about 40 MB for each loaded Firefox model; about 100 MB for each OPUS-MT or Argos model.
* An Internet connection only to download models.

## What it includes

* Simultaneous translation of NVDA speech, without blocking NVDA.
* Three model families that can be combined:
  * **Firefox Translations** (Mozilla): about 120 models, all paired with English. The fastest and lightest; recommended for simultaneous translation.
  * **OPUS-MT** (University of Helsinki): more than 900 language pairs.
  * **Argos Translate**: 100 pairs, all paired with English.
* Chained routes: if there is no direct model, translation goes through English (for example French → English → Spanish).
* Automatic language detection, also sentence by sentence in mixed texts, with an optional 176-language detector.
* Model manager with checkboxes, filters, batch downloads that can be paused, resumed and cancelled, verification, export and import.
* Translation of the selection and of the clipboard, optionally shown in a dialog next to the original and copied.
* “Write translated”: type in your language, choose the target language and the translation is pasted into the field where you were (a chat, an email, a form).
* **Translation of whole files** with progress and cancellation, keeping their formatting: EPUB and FB2 books, Word, OpenDocument, RTF, PowerPoint, Excel, web pages, subtitles, localization files and more (over 60 extensions), with no external programs.
* **Translate a long text**: type, paste or open a text, translate it with progress and save the translation with formatting (Word, OpenDocument, RTF, HTML, EPUB, Markdown or plain text).
* Sounds when enabling and disabling, and a sound while a long text is being translated.
* Per-application profiles, a glossary of custom terms and list configuration.
* **Control+H** help on every option.
* Spanish and English interface, translatable into other languages.

## Getting started

1. **Assign your keys.** XeTranslate comes with no keys assigned, so it never clashes with NVDA or other add-ons. Go to the NVDA menu, Tools, XeTranslate, “Assign keys (input gestures)” and assign at least “Toggles simultaneous translation” and “XeTranslate command layer”. The “Assigning keys” section explains how. Meanwhile, everything can be done from the menu.
2. **Download a model.** NVDA menu, Tools, XeTranslate, Model manager. Check with **Space** “English → Spanish” from Firefox (or the pair you need) and “Language detection (176 languages)”, and press **Download checked** (Alt+K). You can keep working: NVDA will tell you when it finishes.
3. **Turn translation on** with the key you assigned, or from the Tools menu, XeTranslate, “Toggle simultaneous translation”. You will hear the enabling sound and “Simultaneous translation enabled”.

## Add-on menu

NVDA menu (NVDA+N), Tools, XeTranslate:

* **Toggle simultaneous translation.**
* **Write translated...**: opens the dialog to type a text and paste it translated into the field that had the focus (“Write translated” section).
* **Translate a file...**: translates a whole file into another language (“Translate a file” section).
* **Translate a long text...**: type, paste or open a text, translate it and save it with formatting (“Translate a long text” section).
* **Model manager...**
* **Options...**: opens the XeTranslate category in NVDA settings.
* **Assign keys (input gestures)...**: opens NVDA's Input gestures dialog.
* **Check for updates...**: checks whether there is a new version of the add-on and new translations or manuals (“Updates” section).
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
* **XeTranslate command layer**: after pressing it you hear the opening sound; then press a letter (list below).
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
* **H**: layer help: a window with one key per line, which you can move through with the arrow keys or by list items.

Any other key leaves the layer with the closing sound; pressing the layer key again also closes it.

## Translating the selection and the clipboard

With the commands “Translates the selected text” (letter S in the layer) and “Translates the clipboard text” (letter C), XeTranslate says “Translating...” and then the translation. If the text is long and takes a while, a soft sound repeats until it finishes (it can be turned off in the options). These translations use the source and target languages from the options.

In Options, “Customize text tools”, you can also choose:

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
* It needs a model from the language you write in to the target language, direct or through English (for example, Spanish → English).

## Translate a file

Translates a whole file into another language and creates a new file of the same format, keeping its structure and formatting: styles, headings, tables, images, subtitle timings, localization keys... The original is never modified.

1. Open Tools, XeTranslate, “Translate a file...”, or use the letter F in the layer or the key you assigned.
2. In **File to translate**, type the path or press **Browse** (Alt+W).
3. Choose the **Source language** (“Automatic” detects it with a sample of the whole document) and the **Target language**. They are remembered for next time.
4. **Save the translation as** suggests the same name with the language in brackets, next to the original, for example “novel (en).epub”. You can change it with **Change destination** (Alt+N).
5. Press **Translate** (Alt+R).

While translating:

* The **Progress** bar and the **Status** field tell the percentage, how many fragments are done and roughly how long is left.
* **Cancel the translation** (Alt+C) stops it at once. No half-written file is saved.
* You can close the dialog and keep working, even with simultaneous translation in another window: NVDA tells you when it finishes. Reopening the dialog shows the progress. The state command (letter E) also reports it.
* When it finishes, **Open the translated file** (Alt+E) and **Open the folder** (Alt+L) take you to the result.

Repeated fragments (very common in subtitles and spreadsheets) are translated only once. As a reference, on an i9-12900K processor a book of about 250 pages takes about 5 minutes, and a 60,000-character story about 14 seconds.

### Supported formats

All of them with no external programs (the **Supported formats** button lists them):

* Books: EPUB (.epub) and FictionBook (.fb2).
* Documents: Word (.docx, .docm, .dotx, .dotm), OpenDocument (.odt, .ott and the flat .fodt, .fods, .fodp), RTF (.rtf), text (.txt, .text, .nfo) and Markdown (.md, .markdown).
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

PDF and old Word documents (.doc) are not supported: convert them first to DOCX, ODT, RTF or text with your word processor.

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

The translations you request (file, long text, selection, clipboard, write translated and translate again) run one at a time. If you request another while one is running, NVDA says “Wait: a translation is already in progress” and which one; when it finishes, you can request the next one.

This way part of the translator is always free for simultaneous speech translation, which keeps working normally in any window while a file is being translated. Measured with a 468,000-character document: during its whole translation, simultaneous speech took 51 milliseconds per sentence on average and 86 at most. If you lower “Simultaneous translations” to 1 in Advanced options, speech may be delayed while a file is being translated; 2 is recommended.

## Updates

XeTranslate keeps itself up to date in two ways, both configurable in Options, “Advanced options”.

### New versions of the add-on

* With **Check for add-on updates automatically** enabled (it is by default), XeTranslate checks GitHub a few seconds after NVDA starts and then once a day for a new version. If there is no connection or nothing new, it says nothing.
* You can also check whenever you want with Tools, XeTranslate, **Check for updates...**, which always reports the result.
* If there is a new version, a window opens with the new and installed **version**, the download size and the **What's new** of that version in your language, which you can read with the arrow keys. Its buttons:
  * **Download and install** (Alt+D): downloads the version, checks that it is authentic and complete, installs it and offers to restart NVDA. Models and settings are kept.
  * **Remind me later** (Alt+R or Escape): does not install now; you will be told again at the next check.
  * **Skip this version** (Alt+S): does not tell you about that version again (you can install it later with Check for updates).
* Security: every published version includes a manifest digitally signed by the author (3072-bit RSA). XeTranslate only installs a package if the signature is valid, its size and SHA-256 match the signed ones, and it really is XeTranslate in the announced version. An altered or replaced package is not installed. Everything goes over HTTPS.

### Translations and manuals

With **Update languages and documentation automatically** enabled (it is by default), XeTranslate downloads, at most once a day, new or corrected interface translations and manuals as soon as they are published in the repository, without waiting for a new version of the add-on. For example, if someone translates XeTranslate into another language, you will get it without reinstalling anything. When they are updated, NVDA tells you and the changes appear after restarting NVDA.

It uses the author's Actualizador-Recursos-NVDA system: <https://github.com/hxebolax/Actualizador-Recursos-NVDA>. To translate XeTranslate into another language, see the “Interface language” section.

If you disable **Allow Internet connection to download models**, XeTranslate does not check for updates either.

## Control+H help

In any add-on window (manager, options, advanced options, profiles, glossary, list configuration), **Control+H** says the name of the focused control, what it is for, what changes if you modify it and which value is recommended.

## Add-on lists

All lists (models, downloads, glossary) work the same way:

* **Up and down arrows**: change row.
* **Left and right arrows**: read the previous or next column of the current row.
* **Control+1 to Control+9**: read that column directly.
* **Space**: check or uncheck the checkbox (in the model list). Space never opens anything.
* **Control+A** checks all and **Control+Shift+A** unchecks all.
* **Enter**: main action (in Models, the information; in Downloads, the error explanation).
* **Applications key** or Shift+F10 in Downloads: menu with the possible actions.

What is said when moving through columns, and which columns the manager shows and in what order, is chosen in Options, “Configure lists and columns”.

## Model manager

A non-modal window: you can close it and downloads continue.

### Filters

* **Source** (Alt+S) and **Target** (Alt+T): model languages. When opening, the target is the configured one.
* **Provider** (Alt+P): All, Firefox, OPUS-MT, Argos or the language detector.
* **Show** (Alt+W): “Recommended and installed” (the best option per pair and provider), installed only, available only or all compatible (includes large, slower variants).
* **Search** (Alt+R): filters as you type by language name or identifier.

### Model list

* **Models** (Alt+L), with configurable columns: language pair, provider, version, download size, state and chrF quality (only OPUS-MT publishes it).
* States: “Installed”, “Available”, “Queued”, “Downloading 45 %”, “Verifying”, “Extracting”, “Converting”, “Testing”, “Activating” and “Not compatible”, with the reason.
* **Summary area** (Alt+Y): how many models there are and how many are checked; whether the filtered pair needs two chained models; catalog date.

### Buttons

* **Download checked** (Alt+K): downloads and installs the checked models, or the focused one if nothing is checked. It first tells you the total size.
* **Remove checked** (Alt+D): deletes the checked installed models from the disk, with confirmation.
* **Cancel downloads** (Alt+C): stops all downloads in progress (they can be resumed later).
* **Refresh catalog** (Alt+G): checks what Firefox, OPUS-MT and Argos offer.
* **Information** (Alt+I or Enter): model details, license and attribution.
* **Use as preferred** (Alt+F): fixes the model for its pair when there are several.
* **Verify** (Alt+V): checks the files with SHA-256 checksums.
* **Export** (Alt+X) and **Import** (Alt+M): “.xtmodel” packages to install on computers without Internet.
* **Close** (Alt+O or Escape).

### Downloads and tasks

The **Downloads and tasks** list (Alt+A) shows all downloads and installations: in progress, queued, paused, failed and completed, with their progress, speed and remaining time. Only the actions valid for the focused download are enabled:

* **Pause** (Alt+U): stops the download keeping what has been downloaded.
* **Resume** (Alt+E): continues a paused, cancelled or failed download from where it stopped; if the server does not allow it, it starts again. For Firefox models, files that are already complete and verified are not downloaded again.
* **Error explanation** (Alt+N or Enter): explains what went wrong (no connection, Internet disabled, not enough space, damaged file, resource withdrawn...) and what to do.
* **Clear history** (Alt+H): removes completed, failed or cancelled, paused, or all finished entries. It does not delete installed models.

Below you can see the free disk space and how much the models use. NVDA announces when each download finishes even if the manager is closed (this can be changed in Advanced options).

## Options

NVDA menu, Preferences, Settings, “XeTranslate (translator)” category. Every option has Control+H help.

* **Source language**: “Automatic (detect)” or a fixed language. With a fixed language, text that is clearly already in the target language is kept.
* **Target language**: by default, the NVDA interface language.
* **If the language is not detected, assume**: for very short or ambiguous texts. By default the original is kept.
* **Enable translation when NVDA starts.**
* **Detect mixed languages sentence by sentence.**
* **Keep text that is already in the target language.**
* **Do not translate NVDA roles and states already spoken in its language** (“button”, “checked”...).
* **Switch the voice to the target language.**
* **Translate say all.**
* **Show the translation in braille** (off: braille keeps the original).
* **Play sounds when enabling and disabling**: also when entering and leaving the command layer.
* **Play a sound while a long text is being translated**: when translating the selection, the clipboard or a written text, if it takes a while, a soft sound plays until it finishes. Simultaneous speech translation never uses it.
* **Allow Internet connection to download models**: if turned off, XeTranslate does not use the network at all.
* **Detection confidence threshold** (45 recommended).
* **Minimum letters to translate a text** (2 recommended).
* **Maximum wait time for a translation**: if exceeded, the original is read (2500 ms recommended).
* **Synchronous wait**: 0 (recommended) means NVDA never stops to wait for a translation.

Panel buttons: **Model manager**, **Advanced options**, **Per-application profiles**, **Custom terms (glossary)**, **Configure lists and columns** and **Customize text tools**.

### Text tools

* **Show the translation of the selection in a dialog** (off by default).
* **Show the translation of the clipboard in a dialog** (off by default).
* **Also copy the translation to the clipboard** (off by default).
* **Restore the clipboard after pasting a written text** (on, recommended).

The sections “Translating the selection and the clipboard” and “Write translated” explain how they work.

### Advanced options

* **Beam size** (1 recommended: the fastest and allows instant cancellation).
* **Threads per model** (1) and **Simultaneous translations** (2).
* **Models loaded at once** (2): more models switch language without waiting but use more memory.
* **Translation cache entries** (4000; 0 disables it).
* **Allow pivot routes**: chain two models when there is no direct one.
* **Preferred family when there are several**: Firefox (recommended), OPUS-MT or Argos.
* **Simultaneous downloads** (2).
* **Check for add-on updates automatically** and **Update languages and documentation automatically**: see the “Updates” section.
* **Download notifications**: none, when finished or failed, or also every 25 %.

### Per-application profiles

For each application (by the name of its NVDA module, for example “firefox” or “winword”): translate following the general setting, always or never, with its own source and target languages. **Add application** suggests the last application used. It can also be changed on the fly with the command “Changes the translation mode for the current application” (letter P in the layer).

### Custom terms (glossary)

Translations that take priority:

* **Replace the whole text before translating**: when the whole fragment matches (for example, the “Home” button will be said as “Inicio”).
* **Correct words in the translation**: changes a word inside any translation.

Each entry states the source language (or “Any”), the target language and whether it matches case. **Import** accepts JSON or tab-separated text (source, target, original, translation).

### Configure lists and columns

* What is said when reading a cell: row number, column name and content (if all three are off, the content is still read).
* Model manager columns: check them to show them and order them with **Move up** and **Move down**. **Reset** restores the factory values.

## How simultaneous translation works

When NVDA is about to speak, XeTranslate receives the text before the synthesizer. If the translation is already in memory, it is spoken instantly. Otherwise the original speech is postponed for a few milliseconds while the DLL translates in the background, and then the translation is spoken in the same order, with all pauses, pitch changes and say all indexes. Pressing Control, moving the focus or any other speech cancellation discards what is pending: a cancelled message never comes back. If something fails or takes too long, the original is read once.

Password fields, character-by-character spelling, NVDA's own interface and its add-ons, and anything on the secure desktop are never translated.

## Where data is stored

Models, the catalog and the glossary are stored in the NVDA configuration folder, “xeTranslate” subfolder (in a portable copy, inside its configuration folder). They are kept when the add-on is updated. When uninstalling, that folder is kept; delete it manually if you want to recover the space.

## Interface language

The add-on follows the NVDA language: Spanish or English for now. To translate it into another language, use the `xeTranslate.pot` template from the repository with Poedit (see docs/Traducciones.md in the project).

## Privacy

* Translation and detection are completely local.
* Only “Refresh catalog” and downloads connect to the providers' official servers (Mozilla, University of Helsinki, Argos, GitHub and Facebook for fastText), always over HTTPS and never with your text. Firefox files are checked with the SHA-256 checksums published by Mozilla.
* Nothing you translate is logged. The translation cache lives only in memory.

## Licenses

XeTranslate is free software: Copyright (C) 2026 Héctor J. Benítez Corredera, under the GNU GPL version 2 or later (the same license family as NVDA). Third-party components and their licenses are in AVISOS_TERCEROS.txt and in “About XeTranslate”.

Models are not included; they are downloaded from their authors:

* Firefox Translations (Mozilla): MPL 2.0.
* OPUS-MT (Helsinki-NLP, Tatoeba Challenge): CC-BY 4.0. Cite: Tiedemann and Thottingal, “OPUS-MT — Building open translation services for the World”, EAMT 2020.
* Argos Translate: license and attribution in each package README (Information button).
* fastText lid.176: CC BY-SA 3.0 (Facebook AI Research).

## Troubleshooting

* **Nothing happens when pressing a key**: the add-on has no keys; assign them in Input gestures (“Assigning keys” section) or use the menu.
* **Nothing is translated**: with the state command (letter E in the layer) check that translation is on and that there is a model for your languages. With automatic source and very short texts, install the detector or choose a language in “If the language is not detected, assume”.
* **Translating says “Wait: a translation is already in progress”**: finish or cancel the previous translation (in Translate a file or Translate a long text) and try again.
* **A file cannot be translated**: check that its format is in the list of supported formats and that the file is not damaged or locked by another program. For PDF or .doc, convert it first.
* **Write translated pastes nothing**: check that the focus was in a text field before opening the dialog. If it was not, the translation stays on the clipboard and you can paste it with Control+V.
* **A model shows as “Not compatible”**: OPUS-MT “tiny” models are not yet supported in that family. Choose another model for the pair (there is usually a Firefox or OPUS-MT one).
* **A download fails**: move to it, press Error explanation and follow the advice; Resume is usually enough.
* **NVDA is slow or uses a lot of memory**: use Firefox models, reduce “Models loaded at once” or avoid the “big” variants.
* **If NVDA stopped responding**: restart it without add-ons (Exit menu, “Restart with add-ons disabled”, or hold Shift while starting NVDA) and disable XeTranslate in the add-on store.
