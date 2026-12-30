# Use Case 9: Capture from your phone

**Goal:** Save a link, an idea or a voice note from your phone, and let KeyBrain file it with the rest.

Everything you save lands in `inbox/` as a note. The computer that runs KeyBrain files it at its next scheduled run, or when you run `kb process`. Your phone needs no KeyBrain install.

Pick one of the three ways below.

## 1. Obsidian Quick capture (text or voice)

Needs your vault on the phone through the sync you already use (Obsidian Sync, iCloud, Google Drive or similar), and Obsidian 1.14 or later on iOS/iPadOS 26, or Obsidian 1.16 or later on Android 8.

1. In Obsidian on the phone, open **Quick capture** and tap the capture location at the top.
2. Tap **+**, name it `KeyBrain`, choose your vault, pick **New note** and set the folder to `inbox`.
3. Tap **Save**.

Now you can paste a link or type an idea and it becomes a new note in `inbox/`. Tap the microphone for a voice note: Obsidian writes the transcript into the note, on iOS and on Android 13 or later. Turn on **Save Audio File** in the capture settings if you also want the recording. On Android 8 to 12, voice capture records audio without a transcript; type the idea instead, or send a voice message to Hermes (below), which transcribes it.

To capture without opening Obsidian:

- **iPhone:** add the Quick Capture widget to the Lock Screen, Control Center or Home Screen.
- **Android:** add the Quick Settings tile (**Quick capture 1**), and touch and hold it to pick the `KeyBrain` location.

## 2. The KeyBrain plugin in Obsidian mobile

If KeyBrain for Obsidian is on in your vault (the installer turns it on, see `kb obsidian`), its **Save to KeyBrain** command and brain icon work on mobile too. Selecting text and choosing **Send the selected text to the inbox** also works. Search, ask and processing need the desktop app.

## 3. WhatsApp, Telegram or Signal through Hermes

If you use [Hermes Agent](https://hermes-agent.nousresearch.com/docs/llms.txt) on the computer that has your vault, its messaging gateway lets you write to it from Telegram, WhatsApp, Signal and other apps, and it transcribes voice messages. The KeyBrain installer adds the `keybrain` skill to Hermes, so you can send:

```
Save to KeyBrain: https://example.com/article
```

Hermes runs `kb "…"` and the link lands in `inbox/`. Set up the gateway with Hermes' own guides (Telegram, WhatsApp, Signal). For WhatsApp, Hermes offers a built-in bridge through WhatsApp Web (Baileys) and Meta's official Business Cloud API; pick the one that fits your account.

## Tips

- Quick capture is the fastest way and works offline: the note syncs when the phone is back online.
- A link alone is enough. When KeyBrain files it, the agent fetches the page and writes the summary.
- Anything you save from the phone is filed like any other note, so `kb search` and `kb ask` find it once it is processed.

## Sources

- Obsidian Quick capture: https://obsidian.md/help/quick-capture
- Obsidian URI `capture` action: https://obsidian.md/help/Extending+Obsidian/Obsidian+URI
- Hermes Agent messaging gateway and voice transcription: https://hermes-agent.nousresearch.com/docs/llms.txt
