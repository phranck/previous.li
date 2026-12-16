"""Physical boot reports. Run site/stamp.py to refresh both pages."""

from dataclasses import dataclass
from html import escape


@dataclass(frozen=True)
class Report:
    """Issue and comment IDs in phranck/previously (linux) or phranck/previously-bm (bare)."""

    issue: int
    comment: int
    result: str
    limited: bool = False


@dataclass(frozen=True)
class Test:
    board: str
    medium: str
    linux: Report | None = None
    bare: Report | None = None


PI4 = "Pi 4 Model B"
PI400 = "Pi 400"
PI500 = "Pi 500"
PLUS = "Pi 500+"
PI5 = "Pi 5"
DUAL = "CM4-DUAL-ETH-BASE"
IO = "CM4-IO-BASE-B Rev4"

PI_PRODUCTS = "https://www.raspberrypi.com/products/"
BOARD_LINKS = {
    PI4: PI_PRODUCTS + "raspberry-pi-4-model-b/",
    PI400: PI_PRODUCTS + "raspberry-pi-400/",
    PI5: PI_PRODUCTS + "raspberry-pi-5/",
    PI500: PI_PRODUCTS + "raspberry-pi-500/",
    PLUS: PI_PRODUCTS + "raspberry-pi-500-plus/",
    DUAL: "https://www.waveshare.com/cm4-dual-eth-base.htm",
    IO: "https://www.waveshare.com/cm4-io-base-b.htm",
}

TESTS = (
    Test(PI4, "microSD",
         Report(813, 7662428184,
                "The Pi started offline and reached the NeXTSTEP welcome screen. The test stopped there."),
         Report(797, 7748488433,
                "All six starts reached the desktop, including after an update and a switch back.")),
    Test(PI4, "USB stick",
         Report(658, 7268961323,
                "An earlier version started from the stick. Web Admin worked after setup."), None),
    Test(PI4, "USB SSD"),
    Test(PI400, "microSD"),
    Test(PI400, "USB stick"),
    Test(PI400, "USB SSD"),
    Test(PI5, "microSD",
         Report(813, 7658123029,
                "The desktop appeared with Ethernet connected and came back after a restart."),
         Report(797, 7746602057,
                "All six starts reached the desktop. The Pi kept the update after a restart.")),
    Test(PI5, "USB stick", None,
         Report(858, 7701103694,
                "The emulator started from USB with a rescue card inserted. We still need to try without it.", True)),
    Test(PI5, "USB SSD"),
    Test(PI5, "NVMe"),
    Test(PI500, "microSD", None,
         Report(797, 7747759883,
                "All six starts reached the desktop. Settings and the test disk survived switching versions.")),
    Test(PI500, "USB stick"),
    Test(PI500, "USB SSD"),
    Test(PLUS, "microSD"),
    Test(PLUS, "USB stick"),
    Test(PLUS, "USB SSD"),
    Test(PLUS, "NVMe"),
    Test(DUAL, "eMMC",
         Report(826, 7732417747,
                "The CM4 reached the desktop twice from power-on without a Mac or USB stick. It shut down cleanly."),
         Report(880, 7745183064,
                "The desktop appeared. Keyboard, mouse, F12, HDMI and Web Admin worked.")),
    Test(DUAL, "USB stick",
         Report(826, 7718574697,
                "A Mac helped the CM4 start from the stick. Starting on its own and restarting still need testing.", True),
         None),
    Test(DUAL, "USB SSD"),
    Test(DUAL, "microSD (Lite)"),
    Test(IO, "eMMC", None,
         Report(877, 7744661564,
                "The CM4 reached the desktop from built-in storage with no Mac, USB drive or card attached.")),
    Test(IO, "USB stick"),
    Test(IO, "USB SSD"),
    Test(IO, "microSD (Lite)"),
    Test(IO, "NVMe"),
)

EDITIONS = ("Raspberry Pi OS", "Bare metal")


def with_summary(home):
    start = "        <!-- Hardware summary -->"
    end = "        <!-- End hardware summary -->"
    lines = ['        <div class="hardware-summary">']
    for edition, field in zip(EDITIONS, ("linux", "bare")):
        names = dict.fromkeys(test.board for test in TESTS
                              if (report := getattr(test, field)) and not report.limited)
        lines.extend([
            '          <div>',
            f'            <h3 id="hardware-{field}">{escape(edition)}</h3>',
            f'            <ul aria-labelledby="hardware-{field}">',
        ])
        for name in names:
            device = escape(name)
            if name.startswith("CM4-"):
                device = f"Compute Module 4 on Waveshare <span>{device}</span>"
            lines.append(f'              <li>{device}</li>')
        lines.extend(['            </ul>', '          </div>'])
    lines.append('        </div>')
    first = home.index(start) + len(start)
    last = home.index(end, first)
    return home[:first] + "\n" + "\n".join(lines) + "\n" + home[last:]


def board_links():
    """Keep the full board list independent of test status and the active filter."""
    boards = []
    carriers = []
    for board in dict.fromkeys(test.board for test in TESTS):
        link = f'<li><a href="{BOARD_LINKS[board]}">{escape(board)}</a></li>'
        if board.startswith("CM4-"):
            carriers.append(link)
        else:
            boards.append(link)
    return "\n".join(boards), "\n".join(carriers)


def indicator(status):
    symbol = {"Booted": "✓", "Limited": "!", "Unverified": "?"}[status]
    return f'<span aria-hidden="true" class="lamp lamp--{status.lower()}">{symbol}</span>'


def pending(test, edition):
    if test.medium == "microSD (Lite)":
        return "This slot needs a CM4 Lite. We tested a CM4 with built-in storage instead."
    if test.board in (PI400, PLUS):
        return f"We haven’t tested the {test.board} yet. All its startup options are still open."
    if test.medium == "USB stick" and test.board in (PI4, PI5):
        return "We still need to start from the stick with the microSD card removed."
    if test.medium == "eMMC":
        return "We’ve only confirmed startup from built-in storage on this board with bare metal."
    if test.medium == "microSD":
        return "Only the bare metal version has reached the desktop from a card in our tests."
    version = "the bare metal version" if edition == "Bare metal" else "Raspberry Pi OS"
    drive = {"USB stick": "a USB stick", "USB SSD": "a USB SSD", "NVMe": "an NVMe drive"}[test.medium]
    return f"We haven’t confirmed that {version} starts from {drive} on this board."


def column_header(name):
    label = escape(name)
    visible = label.replace("Raspberry ", '<span class="raspberry">Raspberry </span>')
    return (f'<th scope="col"><button type="button" aria-label="Sort by {label}">'
            f'{visible}</button></th>')


def matrix():
    rows = []
    for row, test in enumerate(TESTS):
        board = escape(test.board)
        medium = escape(test.medium)
        cells = []
        for column, (edition, report) in enumerate(zip(EDITIONS, (test.linux, test.bare))):
            status = "Unverified"
            if report:
                status = "Limited" if report.limited else "Booted"
            rank = ("Booted", "Limited", "Unverified").index(status)
            detail = report.result if report else pending(test, edition)
            tip = f"tip-{row}-{column}"
            label = f"{board}, {medium}, {edition}: {status}"
            cells.append(
                f'<td data-sort="{rank}"><button type="button" class="status" aria-label="{label}" aria-describedby="{tip}">'
                f'{indicator(status)}<span class="result">{status}</span></button>'
                f'<span id="{tip}" class="tip" role="tooltip" popover="manual">{escape(detail)}</span></td>'
            )
        rows.append(f'<tr><th scope="row">{board}</th><td class="medium">{medium}</td>{"".join(cells)}</tr>')
    return "\n".join(rows)


# Supporting checks for the notes below, kept out of the visitor-facing page.
# previously: 816, 826 (7732307166), 827.
# previously-bm: 17, 858 (7685532363), 797 (7749853047), 877 (7744528054),
# 564 (7735078070), 566 and docs/getting-started.md#compute-module-4.
def page(home, stamp):
    """Reuse the home page's stamped assets, navigation and footer."""
    def fragment(start, end):
        first = home.index(start)
        return home[first:home.index(end, first) + len(end)].replace('="site/', '="../site/')

    assets = fragment('<link rel="icon"', '</style>')
    header = fragment('<header class="bar">', '</header>').replace('href="#', 'href="../#')
    header = header.replace("Sections of this page", "Previously").replace(
        'href="../#hardware"', 'href="./" aria-current="page"')
    footer = fragment('<footer class="foot">', '</footer>')
    headers = "".join(column_header(name) for name in ("Board", "Medium", *EDITIONS))
    rows = matrix()
    boards, carriers = board_links()
    return f"""<!DOCTYPE html>
<!-- Generated by site/stamp.py from site/hardware.py and index.html. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hardware tested with Previously</title>
<meta name="description" content="Compare Raspberry Pi boards, CM4 carriers and boot media tested with Previously on Raspberry Pi OS and bare metal.">
<link rel="canonical" href="https://previous.li/hardware/">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#121218">
{assets}
<link rel="stylesheet" href="../site/kit/nextstep.css?v={stamp('kit/nextstep.css')}">
<link rel="stylesheet" href="../site/hardware.css?v={stamp('hardware.css')}">
<script type="module" src="../site/kit/nextstep.js?v={stamp('kit/nextstep.js')}"></script>
<script type="module" src="../site/hardware.js?v={stamp('hardware.js')}"></script>
</head>
<body>
{header}
<main id="top">
  <section class="section section--workspace">
    <div class="measure">
      <div class="section__head">
        <h1>Hardware</h1>
        <p class="section__lead">This matrix shows which combinations of hardware, Previously edition and boot medium have been tested. We regularly update the results and test new combinations.</p>
      </div>
      <nx-window embedded class="matrix" title="Previously · Hardware tests">
        <div class="board-filter">
          Board
          <nx-popup id="board-filter" aria-label="Board"></nx-popup>
        </div>
        <nx-table>
          <table id="test-matrix" aria-label="Hardware tests" aria-describedby="legend">
            <thead><tr>{headers}</tr></thead>
            <tbody>
{rows}
            </tbody>
          </table>
        </nx-table>
        <div id="legend">
          <span>{indicator("Booted")} Booted directly</span>
          <span>{indicator("Limited")} Limited test</span>
          <span>{indicator("Unverified")} Unverified</span>
        </div>
      </nx-window>
      <div class="hardware-summary board-links">
        <div>
          <h3 id="pi-boards">Raspberry Pi boards and computers</h3>
          <ul aria-labelledby="pi-boards">
{boards}
          </ul>
        </div>
        <div>
          <h3 id="cm4-carriers">Waveshare carrier boards</h3>
          <ul aria-labelledby="cm4-carriers">
{carriers}
          </ul>
          <p>Both use the <a href="{PI_PRODUCTS}compute-module-4/">Raspberry Pi Compute Module 4</a>.</p>
        </div>
      </div>
    </div>
  </section>
  <section class="section section--sunk">
    <div class="measure">
      <div class="section__head">
        <h2>What we checked</h2>
        <p class="section__lead">A direct boot means Previously started from the listed medium on its own.</p>
      </div>
      <div class="limits">
        <h3>microSD</h3>
        <p>Previously BM booted from microSD on the Pi 4 Model B, Pi 5 and Pi 500.</p>
        <h3>USB sticks</h3>
        <p>The Pi 4 booted an earlier version of Previously for Raspberry Pi OS from a USB stick.
          On the Pi 5, Previously BM started from USB with a rescue microSD card inserted.</p>
        <h3>eMMC</h3>
        <p>The Waveshare CM4-IO-BASE-B Rev4 was successfully tested with Previously BM running from eMMC.</p>
        <p>Both editions booted from eMMC on the Waveshare CM4-DUAL-ETH-BASE.</p>
      </div>
    </div>
  </section>
</main>
{footer}
</body>
</html>
"""
