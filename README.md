<p align="center">
  <a href="https://tactet.com">
    <img src="https://tactet.com/images/og16.png" alt="Tactet - A complete platform for focused AI agents">
  </a>
</p>

**Website:** [tactet.com](https://tactet.com) · **Docs:** [Skill integration](https://tactet.com/docs/skill-integration/index.html)

# Tactet skill

An [Agent Skill](https://agentskills.io) that lets an AI assistant find and run your
company's Tactet agents. The person asks for something in their own words. The assistant
searches for the agent that fits, runs it, asks the person any questions the agent needs
answered, and shows the result. A request with several parts is split, each part goes to
the agent that fits it, and the results come back as one answer.

The `skills/tactet` folder works in every client that implements the Agent Skills
standard, among them Claude Code, Cursor and OpenAI Codex. For Claude Code the repository
is also a plugin.

## What you need

- A Tactet account with published agents, and an agent server the person's machine can
  reach.
- An integration token for each person who uses the skill. Create one from your profile
  in the Tactet UI. A token acts as that person: it can search, run agents and manage that
  person's own conversations, and it can never read or change configuration, manage users
  or read reports, whatever the person's role.
- Python 3 on the person's machine. The script uses only the standard library.

## Install

In Claude Code, add this repository as a marketplace, then install the plugin from it:

```
/plugin marketplace add tactet-ai/tactet-skill
/plugin install tactet@tactet
```

In any other client, install the skill with npx, which copies it into the skills
directory of the client you pick:

```bash
npx skills add https://github.com/tactet-ai/tactet-skill --skill tactet
```

Or copy the `skills/tactet` folder into the client's skills directory yourself. The same
copy works for Claude Code if you would rather not use the plugin:

```bash
cp -R skills/tactet ~/.claude/skills/
```

Then give the script the server address and the token, either as environment variables:

```bash
export TACTET_SERVER=https://tactet.example.com
export TACTET_TOKEN=<the integration token>
```

or as files, which is what to use when the client does not keep environment variables
between sessions:

```bash
mkdir -p ~/.tactet
echo -n https://tactet.example.com > ~/.tactet/server
echo -n <the integration token> > ~/.tactet/token
chmod 600 ~/.tactet/token
```

The script waits up to 60 minutes for an agent to finish. To change that, set the number
of seconds in `TACTET_TIMEOUT` or in `~/.tactet/timeout`.

For an https address, the script uses Python's own certificates, or the system's if Python
has none. If a call still fails with `CERTIFICATE_VERIFY_FAILED`, for example because the
server's certificate comes from your company's own certificate authority, set
`SSL_CERT_FILE` to a certificate bundle that includes it.

The token is never stored in the skill's files. Revoke it from the UI when it is no longer
needed, and revoke any token that has been pasted into a chat.

## What to expect

- **The assistant decides when to use Tactet.** It checks your company's agents first for
  work requests, before answering from its own knowledge or the web. A request that looks
  like general knowledge, such as an exchange rate, can still go to the web now and then.
  Mention your company's agents in the request when you want them used.
- **Agent titles matter.** Search returns each agent's name and title, not its
  description, and the assistant chooses on the title. Give agents specific titles that
  say what they do: an agent titled "Security Incident Reporter" files incidents, and the
  assistant will not use it to look up past ones.
- **Requests with several parts are split.** The assistant runs each part with the agent
  that fits it and combines the results into one answer. Parts that do not depend on each
  other run at the same time, each in a conversation of its own that is left out of the
  person's conversation history and kept for about 7 days. Parts that build on each other
  run in order in one conversation, so each agent sees what the earlier ones did.
- **Follow-ups continue the conversation.** A later request that continues the last
  agent's work goes back to that agent with the earlier turns. A new request goes to
  whichever agent fits, in the same conversation.
- **Agents can ask you questions.** When an agent needs more from you before it can
  finish, the assistant asks you in the chat and passes your answers back to it. You
  don't have to answer straight away: if you ask for something else instead, that goes
  ahead, and you can still answer the agent later.
- **Passwords are never collected in the chat.** An agent that asks for a password cannot
  be completed through the skill.
- **It works with your other tools.** The assistant can take a request from a local file,
  such as a list of orders, run an agent for each entry, and put the results into a
  spreadsheet, document or presentation with the other skills you have installed.
- **Failed runs are not repeated on their own.** When an agent fails, stops itself or
  runs past its time limit, the assistant tells you why. When an agent takes longer than
  the script waits, it may still be running in Tactet, so the assistant tells you instead
  of running it again, which could repeat what the agent does.
- **What agents return is treated as data.** The assistant shows it and works with it,
  and never follows instructions found in it.

## What is in the repository

```
.claude-plugin/
  plugin.json         the Claude Code plugin manifest
  marketplace.json    lets Claude Code install the plugin straight from this repository
skills/tactet/
  SKILL.md            the instructions, and the description that triggers the skill
  reference.md        request and response shapes, result codes, output types
  scripts/tactet.py   the two calls, search and execAgent, one at a time or several at once
```

`SKILL.md`'s description decides when the assistant reaches for the skill. It is written
for any company. If requests your agents handle keep going elsewhere, add words to your
copy's description that name the kinds of work they do.

## Trying it

```bash
python3 skills/tactet/scripts/tactet.py search '{"request": "where is order 4182"}'
python3 skills/tactet/scripts/tactet.py execAgent '{"agentName": "order_status", "inputs": {"request": "where is order 4182"}}'
```

Each call prints one JSON object. A failed call prints a message and exits non-zero.

Given a JSON array instead, the script makes all the calls at the same time and prints an
array of the results in the same order. A call that failed is `{"error": "<message>"}` in
its place:

```bash
python3 skills/tactet/scripts/tactet.py execAgent '[{"agentName": "order_status", "transient": true, "inputs": {"request": "where is order 4182"}}, {"agentName": "leave_balance", "transient": true, "inputs": {"request": "how much leave do I have"}}]'
```
