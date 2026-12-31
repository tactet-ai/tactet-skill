# Tactet reference

Both calls are POST, under `/api/exec`, with `Authorization: Bearer <token>`.

## search

Request: `{"request": "...", "tag": "..."}`. The request
is 8 to 10,000 characters, and only the opening 200 characters are used for matching to an agent. `tag` is optional
and filters to agents carrying that tag.

Response:

| field | meaning |
|---|---|
| `agent` | a single agent, `{agentName, agentTitle}`: the one that fits the request. Null when no agent fits. There is no description |

## execAgent

Request: `{"agentName": "...", "convid": "...", "inputs": {...}, "stream": false,
"transient": true}`.
`agentName` is required. Omit `convid` to start a conversation, and send it back to
continue one. Put the person's request in `inputs` under `request`; an agent may take other
inputs too. Leave `stream` false: this script reads one JSON object.

`transient` is an optional boolean, new in Tactet 0.15.0. A transient conversation works
like any other, with asks, answers and follow-ups on its `convid`, but it is left out of
the person's conversation history in Tactet and is kept for 24 hours after its last run
instead of the usual retention. It can still be opened by its `convid`.

| `transient` | effect |
|---|---|
| `true` | the conversation is transient |
| `false` | the conversation is a normal one, listed in the person's history |
| not sent | a new conversation is normal; an existing one keeps its current setting |

The field can go on any call, including a follow-up or an answer to an `ask`, and it
switches the conversation either way. A transient conversation stays transient through
calls that do not send it. Success and failure of the agent are recorded the same way for
both kinds.

The skill sends `transient: true` only when it starts a conversation for one part of a
request it runs in parallel. There is no call that only changes the setting: it changes
with a run of an agent.

A conversation is not tied to one agent. Any agent can run in it, and each sees the earlier
turns, so several requests can share one conversation. `inputs` holds either a request
(a non-empty `request`) or answers to an `ask` (anything else). A request may be sent while
a question is waiting: it runs as usual, and once a request after the question succeeds,
the question is closed. Answers sent when no question is waiting, or without a `convid`,
get `unknownConversation` with the message "There is no question waiting for an answer in
this conversation."

Response: `{success, convid, agentName, agentTitle, output, resultCode, askInput, error}`.
When you name the agent to the person, use `agentTitle`. A run that
did not succeed still answers 200: `success` is false, `resultCode` says why, and
`error.message` carries the message. A run that paused for answers has `success` true and
`resultCode` `ask`, so decide what to do from `resultCode`, not from `success`.

`output` is `{agentName, agentTitle, parts}`. Each part has a `contentType`:

| contentType | fields | what to do |
|---|---|---|
| `text` | `text` | show it as it is |
| `image` | `data` (base64), `mimeType` | describe it; it is not a URL |

## Result codes

| resultCode | meaning | what to do |
|---|---|---|
| `success` | the agent finished | show the output |
| `ask` | the agent needs answers | ask the questions in `askInput`, then call again with the same `convid` and the answers in `inputs`, under the same keys as the blocks (see askInput below) |
| `failCommand` | the agent stopped itself | show the message in `error.message`; it was written for the person |
| `errorInAgent` | the agent has a fault, a system it called failed, or it passed its LLM cost limit | show `error.message`; Tactet has already reported the fault to the agent's developer |
| `callFailed` | the agent server's call to the Tactet service failed, or the agent does not exist or is not open to the person | show `error.message`; worth retrying once |
| `conversationChanged` | another run in the same conversation finished first, so this run's result was not saved. Its effects on outside systems did happen | show `error.message`. Do not run two agents in one conversation at the same time |
| `unknownConversation` | the conversation expired, answers were sent when no question is waiting, or the agent was updated since it asked | `error.message` says which. Start a new conversation without `convid`, or send the request again as a new request |
| `timedOut` | the agent ran past the time limit set for it | say so; do not retry automatically |
| `stopped` | the run was cancelled because a streaming client disconnected; not expected here, as this script does not stream | say so |
| `mustLogin` | the token expired mid-run | ask the person for a new token |
| `unexpected` | an unhandled fault | say the agent failed and report it |

## askInput

`askInput` is a dictionary of **blocks**, each under its own key. An agent can ask several
blocks at once when it runs parts of its work in parallel.

- A **block** is one set of questions: `{"message": "...", "inputs": [...]}`. You can tell a
  block because its `inputs` is a list.
- A **group** is a dictionary of more blocks, one level down. It appears when part of the
  agent ran its own parallel steps.
- The key is the name of the agent function whose run is waiting. An agent that asked once,
  not in parallel, uses the key `main`. Never show the keys to the person; show each block's
  `message` and questions.

Each input is `{"name", "type", "label", "description", "options", "default", "required"}`.
Every input has a `label`; use it when you ask the person for that input.
`type` is `str`, `password`, `text`, `chooseOne` or `chooseMany`. `options` lists the
choices for the two choose types. Answer `chooseOne` with one of the options and
`chooseMany` with a list of them, and every other type with a string. An answer that is
not one of the listed options counts as no answer. An input whose
`required` is false may be left out or sent empty when the person has no answer for it.
Every other input needs a value: an empty answer to it is asked again. Collect a
`password` input the way you collect any password, never as plain chat text.

### Answering

Send the answers in `inputs`, under the **same keys and nesting**, as one dictionary of
input name to answer per block. Keep the same `convid` and `agentName`. Do not resend
`request`: the agent keeps the original request, and anything in `inputs` other than the
answer blocks is ignored.

A single ask:

```json
"askInput": {"main": {"message": "Which city?", "inputs": [{"name": "city", ...}]}}
"inputs":   {"main": {"city": "Paris"}}
```

Two blocks at once, even when both ask for the same name:

```json
"askInput": {"lookup": {"message": "...", "inputs": [{"name": "city", ...}]},
             "forecast": {"message": "...", "inputs": [{"name": "city", ...}]}}
"inputs":   {"lookup": {"city": "Paris"}, "forecast": {"city": "Oslo"}}
```

A group is answered one level down: `{"outer": {"lookup": {"city": "Paris"}}}`.

A block you leave out is asked again on the next result, with the answered ones kept, so
you may answer blocks one at a time. Inside a block, the answers already given are kept
too: when the same block comes back, its `inputs` lists only what still has no value, and
only those need to be sent. A `password` answer is the exception: it is not kept, and is
asked for again. Answers in the old flat shape, such as
`{"city": "Paris"}`, are not refused: they are ignored, and the same questions come back.

## Errors

A call the server refuses, such as a malformed request or a bad token, is not 200. The body
is `{"success": false, "error": {"message": "..."}}`, and the script turns it into a
message on stderr with a non-zero exit. A run that started and did not succeed is different:
it answers 200 with a `resultCode`, as above. 401 means the token
was refused, and 403 means the token may not do that.
