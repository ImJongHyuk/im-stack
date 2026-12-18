# boundary-discipline

Trigger: data or authority crosses a system edge.
Enforced by: judgment; `im-stack` itself refuses an unreadable config with one stderr line naming the file.

Validate at the boundary and trust inside. Boundaries here are CLI
arguments, config and env files, hook payloads, network and provider
responses, subrepo content read at a gitlink, and anything a model wrote.

- At the boundary: parse into the shape you need, refuse what you cannot
  read (exit 2), and say which rule refused it.
- Inside: no re-validation of what the boundary already checked.
- Keep policy at the edge and mechanism inside; do not leak a transport's
  or provider's private shape through a public surface.

Violated when: the same field is re-checked in four functions, or unreadable input falls through to a default and passes.
