# The Clerk Ledger

Who serves as municipal clerk in every Wisconsin city, village and town, and
every clerk change recorded in the Wisconsin Elections Commission's public
directory since 2020. A Wausau Pilot & Review tool.

https://rowanflynnpilot.github.io/wpr-clerk-ledger/ (add `?county=Portage` for another county)

## Embed

Paste this into a Custom HTML block. The script sets the frame's height from
the page's own messages, so the frame grows and shrinks with the county shown
and never gets a second scrollbar. Without the script the frame stays at the
`height` given.

```html
<iframe id="wpr-clerk-ledger" title="The Clerk Ledger: Wisconsin municipal clerks"
  src="https://rowanflynnpilot.github.io/wpr-clerk-ledger/?county=marathon"
  style="width:100%;border:0;display:block" height="1200" loading="lazy"></iframe>
<script>
  window.addEventListener('message', function (e) {
    var frame = document.getElementById('wpr-clerk-ledger');
    if (e.origin !== 'https://rowanflynnpilot.github.io' || e.source !== frame.contentWindow) return;
    if (e.data && e.data.source === 'wpr-clerk-ledger') frame.style.height = e.data.height + 'px';
  });
</script>
```

The address picks what opens:

| Address ends with | Opens |
|---|---|
| `?county=marathon` | That county. The name or its slug (`st-croix`, `fond-du-lac`). Marathon if left off. |
| `?place=37060` | The county of that municipality, with its row highlighted. The number is the state's five-digit code. |
| `?view=all` | The statewide list of counties. |

A long county is a long embed on a phone: Marathon's 56 municipalities run to
about 9,300 pixels at 375 wide.

How it works, the data contracts and the privacy rules are in [CLAUDE.md](CLAUDE.md).
