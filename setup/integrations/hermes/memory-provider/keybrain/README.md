# KeyBrain memory provider for Hermes

Gives Hermes the most relevant notes from your KeyBrain vault before each
message. It only reads the vault; notes still go in through the inbox.

It is **off by default**. To turn it on, run:

```bash
kb hermes-memory on
```

The command explains what changes, asks before doing anything, and then:

1. writes `enabled=on` in `~/.config/keybrain/hermes-memory`;
2. runs `hermes config set memory.provider keybrain`.

Hermes allows one external memory provider at a time. If another one is
selected, the command tells you which one and asks again; `kb hermes-memory off`
puts it back.

## Switches

| Where | Effect |
|---|---|
| `KB_HERMES_MEMORY=on` / `off` | Environment variable. Wins over the config file. |
| `~/.config/keybrain/hermes-memory` | `enabled=on` or `enabled=off`. |
| Hermes `memory.provider` | Must be `keybrain` for Hermes to load it. |

## Settings

Environment variable, or the key in lower case in the config file
(for example `max_tokens=500`).

| Variable | Default | Meaning |
|---|---|---|
| `KB_HERMES_MEMORY_RESULTS` | 3 | Notes per message |
| `KB_HERMES_MEMORY_MAX_TOKENS` | 800 | Approximate token budget for all notes |
| `KB_HERMES_MEMORY_MIN_SCORE` | 40 | Minimum relevance (0 to 100) |
| `KB_HERMES_MEMORY_TIMEOUT` | 6 | Seconds to wait for the search |

## Costs

- Each message carries up to the token budget in extra notes.
- A weak match can bring a note that has nothing to do with the message;
  raise the minimum relevance if that happens.
- The search adds a moment before each answer.
- The notes go to the model provider together with your message.

`kb update` keeps these files up to date and never turns the provider on.
