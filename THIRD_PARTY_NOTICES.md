# Third-party notices

im-stack is MIT-licensed (see `LICENSE`). Parts of it are adapted from the projects below.
Each file that adapts one says so in a comment and is listed here; `im-stack check
--self-contained` fails when a file says "adapted from" but is missing from this list.

## pstack (cursor/plugins)
Source: https://github.com/cursor/plugins/tree/main/pstack
License: MIT. Copyright (c) 2026 Lauren Tan

- `.agents/skills/im-on/SKILL.md`, and with it `playbooks/` and `principles/`: the playbook idea and the principles
  that share a name with pstack's `principle-*` skills; `principles/candor.md` is from poteto-mode
- `.agents/skills/in-your-own-words/SKILL.md`: the /in-your-own-words skill
- `.agents/skills/delegate/SKILL.md`: the worker brief preamble (from /in-your-own-words)
- `.agents/skills/verify/SKILL.md`: "Before you call it verified" (from principle-prove-it-works)
- `gates/decision-log.sh`: from show-me-your-work's log.sh
- `gates/review-receipt.py`: the rebase-surviving review verdict (from the shipping playbook)

## superpowers (obra/superpowers)
Source: https://github.com/obra/superpowers
License: MIT. Copyright (c) 2025 Jesse Vincent

- `.agents/skills/delegate/SKILL.md`: the worker brief preamble (from brainstorming and implementer-prompt)
- `.agents/skills/verify/SKILL.md`: "Before you call it verified" (from verification-before-completion)

## impeccable (pbakaus/impeccable)
Source: https://github.com/pbakaus/impeccable
License: Apache License 2.0, https://www.apache.org/licenses/LICENSE-2.0. Copyright 2025 Paul Bakaus.
Its NOTICE.md covers fonts, platform references and consent rules, none of which are used here.

- `.agents/skills/verify/SKILL.md`: "Before you call it verified" (from critique)

## MIT License text (pstack, superpowers)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
