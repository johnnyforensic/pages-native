# Pages Native

**Create, read and edit genuine Apple Pages documents with an AI agent on a Mac.**

Pages Native writes the native, editable `.pages` object graph. It does not convert a Word file or flatten a document into images. Text remains editable, tables contain real cells, charts contain editable data, and shapes and images remain separate objects. Apple Pages supplies its own native rendering and any features that require the app.

![An excerpt from the five-page Declaration of Independence example, generated as an editable native Pages document](docs/images/declaration.jpg)

*Created directly as a Pages document using the editable [Declaration of Independence example plan](examples/Declaration.json), with Baskerville type, callouts, and native shapes. The original text is from the [National Archives](https://www.archives.gov/founding-docs/declaration-transcript).*

## What can I use it for?

- Create reports, letters, handouts, invitations, book layouts and other native documents.
- Inspect or extract text and structure from existing Pages files, and edit a **copy** with explicit source checks.
- Work with named paragraph/character styles, both word-processing and fixed page-layout documents, sections, tables, tested formulas, charts, graphics, image placement, reviews and more.
- Use Pages itself for native verification, rendering and app-only operations.

This is a **v1 public beta**, not a promise of total compatibility. The research lab has an evidence-scoped [feature matrix](FEATURES.md) covering 298 workflows. The standalone public kit retains the original code and the required synthetic authoring controls except equation-environment controls. The two stock blank templates are captured from your own Pages installation; no Apple app or stock templates are shipped. Use the native equation editor for equation authoring and changes requiring those omitted controls. The full private research corpus and reports are not distributed, so references to some lab examples in the historical documents are contextual, not downloadable test data.

## Have your agent install it for you

Give your Mac-connected agent this repository link and ask:

> Install Pages Native from https://github.com/johnnyforensic/pages-native, following its README. Verify the local Pages version and native controls, preserve any existing installation and my documents, run the public smoke tests, and open a new editable test document in Apple Pages.

You need a Mac with Apple Pages Creator Studio 16.0 (build 7052.0.68 tested), installed at `/Applications/Pages Creator Studio.app`, Python 3.14 with Pillow in the selected interpreter, and the Swift command-line tools (`xcrun swift`). Other app versions, operating systems, and agent hosts have **not** been independently certified. The original v1 was developed and tested in Mac-backed ChatGPT/Codex. A user-reported Grok Bot beta successfully used the core workflow and created a native document. Different agent hosts and other physical Macs still need their own validation. See [practical beta notes](BETA-NOTES.md) for the verified native multi-table and multi-line caption improvements and remaining pagination constraints.

## Manual setup (Mac and Codex)

Here are the manual steps, but it’s much easier to point your AI of choice to this repo and say “Set this up for me.”

If there is **already** a lab or skill, stop and ask your agent to inspect it; do not replace it. Choose a fresh checkout location at the documented path for a new installation.

```sh
git clone https://github.com/johnnyforensic/pages-native.git "$HOME/Pages Format Lab"
cd "$HOME/Pages Format Lab"
python3 install.py
python3 -m unittest discover -s tests -t . -v
```

Install.py verifies the pinned local seeds and required controls before installing the user skill at `~/.codex/skills/pages-native`; it never overwrites a different installed skill. Restart or open a fresh Codex session afterward. It uses your current Python environment; install prerequisites separately through your normal trusted package manager. If a control fails a hash check or your version differs, stop rather than bypassing validation.

For a non-Codex agent, ask it to inspect `skill/pages-native/SKILL.md` and use the repository via its local tool interface. Installation/discovery for that agent is not yet a tested claim.

### Try it

```sh
cd "$HOME/Pages Format Lab"
python3 -m pages_lab doctor
python3 -m pages_lab create examples/Declaration.json "$HOME/Downloads/Declaration-Test.pages"
python3 -m pages_lab check "$HOME/Downloads/Declaration-Test.pages" --spec examples/Declaration.json
```

Open the new file in Pages, edit a text box, save, close, reopen, and export a local PDF to check every page. Do not open an unverified modification of an important original. Follow [the safe native workflow](NATIVE.md) and [verification guide](VERIFY.md).

## Documentation

- [Command guide](COMMANDS.md) — reading, creation, editing, validation and command examples
- [Authoring](AUTHORING.md) — specification format and supported features
- [Practical beta notes](BETA-NOTES.md) — multi-table captions, styles, and pagination
- [Feature matrix](FEATURES.md) and [offline searchable guide](FEATURES.html)
- [Native workflows](NATIVE.md) and [verification](VERIFY.md)
- [V1 checkpoint and remaining gaps](V1.md); [research evidence](REPORT.md)

The original lab independently rechecked 1,010 native controls, 329 PDF checks and 480 rendered pages. The published package has a smaller, self-contained test suite; those historical test figures do not describe a fresh public installation. It does not include the original owner's private documents, full research controls or internal working files. Verify the exact features and compatible build on your machine.

## License

Project source code: [Mozilla Public License 2.0](LICENSE). See [NOTICE](NOTICE) for native fixtures, historical content, Apple assets and trademarks. Pages Native is an independent project, not an Apple product.
