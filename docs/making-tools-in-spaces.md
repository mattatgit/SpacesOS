# Making tools in Spaces

**Product direction · 25 December 2026**

People should be able to make software for themselves and the people they work with, right where they need it. A tool might last an afternoon, belong to a project for its lifetime, or become an app someone uses every day.

The experience below is a design goal. The choice of editor, packaging format and isolation mechanism remains open. This document records the idea for future work and makes no change to the current desktop.

## From a conversation to a Home widget

> Make me a clock for Melbourne, Tokyo and Helsinki.

Arlo shows a working preview above the dock. The person can ask for another city or a 24-hour display, then choose **Add to desktop**, **Edit** or **Discard**. They can try the clock without naming a project, creating a repository or installing a development environment.

**Edit** opens the same draft on a canvas. Select a clock face, sketch a change or describe it in the conversation. Compare versions and restore an earlier one. Returning to the dock should keep the edits. After installation, the widget should still work with the editor closed and the model offline. Someone can come back weeks later and ask Arlo to change it.

A useful test is whether the person can go from “I wish I had this” to using it, changing it and removing it without needing to know how it was built.

## Three ways to make something

| Entry point | Intended role |
| --- | --- |
| Arlo | Start with a request, try the result in conversation and decide what to keep. A task can also provide a temporary progress widget. |
| A lightweight native editor, potentially derived from Centaur | Make Home widgets and small apps. Start blank, duplicate a tool or open an Arlo draft. Use live preview, selection, annotation, conversational editing and version history. |
| Dialogue | Support more involved design and development across platforms. Explore compatibility through explicit application interfaces when useful. |

Centaur is a candidate for the editor. A Spaces edition could use Space membership for collaboration, Arlo for model access and Spaces for installation. It would have little need for a second Host/Guest system, separate invitations or a second agent sign-in. Keep the existing project intact while evaluating reuse. Spaces and installed apps should remain independently usable and releasable.

## One tool can have several forms

A clock may consist entirely of a widget. A text editor could offer both a document window and a scratchpad. The same Bluetooth controls could appear in Settings, Quick Settings and a headphone widget. Connecting the headphones from any of them should update the others.

A small application description could cover three areas.

- **Identity and lifecycle.** Stable app identity, name, icon, version, runtime, dependencies, updates, rollback and removal.
- **Presentations.** Optional windows, desktop widgets, menu bar controls and sidebar views. Specify window behaviour, application menus and any named actions available to Arlo.
- **Data and authority.** Owning Space, private storage, explicitly shared data and permissions required for each operation.

The shell should know how to present a tool without knowing which editor produced it. Each running instance and its windows belong to their originating Space. Keep app installation, pinning in Tools and placing a widget separate. Removing a shortcut or widget should preserve user data.

## A tool for one shared Space

> Give everyone here a board to drop design references and vote on them.

Start with a private preview using sample data. The creator can propose adding it to the project Space. Show who could use it, what it could read and where contributions would go. The Space's membership and permissions govern publication and use. Sharing the tool should never silently publish the creator's conversation, credentials, private references or build workspace.

People can then adapt the board as the project changes. When the project ends, they should be able to retire the tool and decide what to keep of the work made with it.

## What a generated tool may do

Treat building, previewing, installing, granting access and sharing as distinct operations. The interface can keep routine steps short. A successful build grants no additional authority.

- Build beside authorised source and run generated code outside the trusted shell process. A broken widget should be stoppable without bringing down the desktop.
- Give previews disposable state and minimal access. A clock needs time and time-zone data. A currency widget might also need one rates service and its own preferences. Neither needs general access to personal files or host commands.
- Check the person, operation, resource and destination Space when an action runs. A model can propose an action. The execution service checks permission and reports the result. Revisit consent if an update requests wider access.
- Keep personal controls and private activity with the person. A shared Space does not inherit authority over participants' machines. Workspace placement alone provides no process isolation.

See the [Arlo architecture proposal](https://github.com/mattatgit/SpacesOS/pull/24) and the [independent Space experiment](https://github.com/mattatgit/SpacesOS/pull/11) for related work.

## What to learn first

1. **Review Centaur without changing it.** Map generation, preview, editing, packaging and runtime dependencies. Establish what can be reused independently of Host/Guest and what an installed app still requires from the editor.
2. **Use Inkpad to test integration.** Try a continuous title area, standard window controls, focused application menus, safe Close and Quit, native save prompts and dock integration. Record which responsibilities belong to the shell, the runtime and the app.
3. **Build one clock end to end.** Reuse the existing world clock design. Request, preview, edit, place, restart, revise, roll back and remove it. Check that a failed revision leaves the working clock available.
4. **Review before expanding.** Use those results to decide whether to adapt Centaur, which interfaces need a stable specification and how to isolate generated tools. Test a shared tool separately before promising multiplayer creation.
