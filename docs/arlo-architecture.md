# Arlo architecture and decisions

**Agreed direction · 24 December 2026**

**Implementation status ·** The [v0.1 everyday build](https://github.com/mattatgit/SpacesOS/blob/d101c7abffad8625bbb1e716e87af352e496da3a/docs/arlo.md) runs local dock settings in Home. General conversation is the next milestone. The decisions below describe what future versions must preserve.

A person should be able to change models, disconnect a provider or go offline and still open their conversations, inspect decisions and understand what Arlo did. This is the test for choices about storage, permissions and model integration.

## AR-01 · One Arlo, replaceable providers

Spaces owns Arlo’s identity, interface, history, memory, tasks and permissions. Keep three responsibilities separate.

| Component | Responsibility |
| --- | --- |
| Spaces shell and Arlo service | Show the dock, conversation reader and activity views. Select permitted context, store records and report real outcomes. |
| Model provider | Advertise supported capabilities, stream replies, handle cancellation and return structured proposals or errors. Keep provider protocols and authentication inside the integration. |
| Execution service and workers | Check whether the person can perform the specific operation on the resource in the target Space. Run the approved work within that boundary and report its result. |

A reply can suggest a change. Only the execution service can confirm that a change happened. Keep settings changes reversible where supported. Check the resource revision before undoing an earlier change.

The dock, expanded reader and activity widgets are views of the same records. Dismissing a view leaves accepted work intact. Keep personal Arlo conversations distinct from the human chat Sidebar.

## AR-02 · Conversations belong to the person

Keep the authoritative record in Spaces. A provider thread ID is optional metadata. The local reader must work after disconnecting an account.

- Give conversations, messages and tasks stable local IDs. Record the author, time, content, visibility, origin and reply relationship. For each generated reply keep the provider and model that produced it. Preserve authorship across model changes.
- Keep drafts, partial responses, failures and cancellations distinguishable from completed answers. Link retries and alternatives to the original request. Only include relevant, approved turns from the selected branch in subsequent requests.
- Keep attachments, sources, summaries, tool results and permission decisions linked to their origin and audience as those features arrive. Separate credentials from content. A past approval in history cannot authorise new work.
- Design for versioned, portable export and later sync across a person’s devices. Preserve references and attribution. Keep credentials, live grants and provider-specific execution state out of portable history.

## AR-03 · Different models can work at the same time

Select a provider per request or task. A local model can handle settings while another model answers a design question and an authorised coding worker runs tests. Changing a default affects subsequent work. A running task keeps its original provider and permissions until it finishes, is cancelled or is explicitly handed off.

Start with predictable, explicit choices. A Space can limit providers, resources and whether content may leave the device. A local-only rule takes precedence over a personal cloud preference. If a provider fails, keep the request recoverable. Never silently send it to a different provider, account or billing route.

| User action | Context and outcome |
| --- | --- |
| Change model | Continue the selected conversation with a different model using approved context. Preserve earlier messages and their attribution. |
| Ask for a second opinion | Give the invited model the original question and relevant background. Exclude the first answer and summaries that reveal it by default. Attach the independent answer to the same question. Leave the default model unchanged. |
| Ask for a critique | Include the selected answer or proposal explicitly. Link the critique to that answer. |
| Hand off a task | Supply a reviewable summary, permitted artefacts, results and outstanding work. Establish fresh authority for the receiving worker. Provider runtime state cannot be assumed to transfer. |

Before sending existing content to another provider, show the destination and what would be shared, including memory and attachments. Let the person narrow or decline it. Sending to several providers is an explicit choice that can consume multiple allowances.

## AR-04 · Memory is scoped, inspectable and correctable

Conversation history records what was said. Memory records what Arlo should reuse and why. Preserve the source, date, audience, scope and lifetime of each remembered fact or decision. Distinguish an explicit instruction from an inference. Prefer explicit decisions and track which earlier decision a correction supersedes.

| Scope | Example and lifetime |
| --- | --- |
| Personal | A writing preference, until changed or forgotten. |
| Space | A local-only data policy, enforced by Spaces while applicable. |
| Project | An approved interface decision, until superseded. |
| Conversation or task | A temporary instruction that expires with that work. |
| Shared | A deliberately published project decision, accessible only to authorised participants. |

People can inspect, correct, forget and selectively share memory. Explain why a memory was used and let people inspect outgoing context. Apply visibility and deletion to derived summaries and indexes too. Distinguish forgetting a preference from deleting its source conversation. Enforce policy independently of model memory.

Private chats, drafts, attachments and memories stay private by default. Publishing to a shared Space is a separate, deliberate action. Collaborators can draw on approved shared knowledge with different permitted models while retaining their own personal context.

## AR-05 · Keep consent personal and execution scoped

A private conversation in Home may eventually commission work in a Development Space. Keep the conversation, consent and personal progress with the person. Run the worker beside the authorised source. Bind the task to the initiating user, origin, execution Space, resource, operation, permission and visibility. Recheck authority before side effects. Navigation cannot retarget a task or broaden access.

Show measured progress or real activity events. After dismissal the person can return to the same task, stop it or respond to a request for approval. An interrupted run requires an explicit retry. A late result must never commit a cancelled operation.

The current host workspaces share a Unix account. UI visibility rules alone cannot isolate files, processes or credentials. Keep the separate guest experiment independent of everyday Arlo. Stronger isolation and cross-Space execution need their own review.

## Delivery boundaries

**v0.2 · Home conversations.** Add opt-in [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source) and [streamed Responses](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference) alongside the existing offline settings model. Keep a local record with stable reply links, provider attribution, drafts and cancellation. A new conversation starts empty. Preserve existing local data through migration. Give cloud chat no tools or OS authority. Verify plan permission separately from sign-in. No automatic pay-as-you-go fallback.

**Later milestones are provisional.** The order can change with everyday use.

- **v0.3** — Expanded reading, rich formatting and history navigation.
- **v0.4** — [Codex App Server](https://developers.openai.com/siwc/token-sharing-open-source/codex-app-server) as a first execution runtime, persistent task widgets, approvals and cancellation.
- **v0.5** — Personal and project memory, correction, provenance and context inspection.
- **v0.6** — Additional providers, model switching, independent opinions and critiques.

The first cloud integration does not decide future providers. Automatic routing, the sync and export formats, shared-memory publication controls and the final worker isolation mechanism remain open. Record later changes with their rationale in the [decision log](decisions.md).
