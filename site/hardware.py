"""Physical boot reports. Run site/stamp.py to refresh both pages."""

from dataclasses import dataclass
from html import escape


@dataclass(frozen=True)
class Report:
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
TESTS = (
    Test(PI4, "microSD",
         Report(813, 7662428184, "Rev 1.5 reached Welcome offline with the NeXTSTEP 3.3 "
                "image from run 48985017360. The test stopped there."),
         Report(797, 7748488433, "The signed update and rollback test reached Workspace "
                "on six starts with build 3eacdfe30.")),
    Test(PI4, "USB stick",
         Report(658, 7268961323, "The earlier Imager image from PR 663 booted into NeXTSTEP "
                "from a USB stick. Web Admin answered after first setup."), None),
    Test(PI4, "USB SSD"),
    Test(PI400, "microSD"),
    Test(PI400, "USB stick"),
    Test(PI400, "USB SSD"),
    Test(PI5, "microSD",
         Report(813, 7658123029, "Model B Rev 1.1 reached Workspace with Ethernet connected "
                "and returned after restart using the same image as the Pi 4 card."),
         Report(797, 7746602057, "Build 3eacdfe30 rejected a mismatched update, kept a valid "
                "one after restart and reached Workspace on six starts.")),
    Test(PI5, "USB stick", None,
         Report(858, 7701103694, "The USB test reached the emulator with a rescue SD card "
                "still inserted. Boot without a card and upgrades on USB remain unverified.", True)),
    Test(PI5, "USB SSD"),
    Test(PI5, "NVMe"),
    Test(PI500, "microSD", None,
         Report(797, 7747759883, "Six starts reached Workspace on 3eacdfe30. Switching "
                "between kernel slots and back preserved the settings and test disk.")),
    Test(PI500, "USB stick"),
    Test(PI500, "USB SSD"),
    Test(PLUS, "microSD"),
    Test(PLUS, "USB stick"),
    Test(PLUS, "USB SSD"),
    Test(PLUS, "NVMe"),
    Test(DUAL, "eMMC",
         Report(826, 7732417747, "Version 1.14.0 reached NeXTSTEP 3.3 Workspace on two "
                "cold starts without a Mac or USB stick. The guest shut down cleanly."),
         Report(880, 7745183064, "Build ebd384a2b reached Workspace. Keyboard, mouse and F12 "
                "worked through the external USB controller. HDMI 1 and Web Admin worked.")),
    Test(DUAL, "USB stick",
         Report(826, 7718574697, "A Mac supplied the boot files to RAM. Linux 1.14.0 ran "
                "from USB with eMMC disabled. Both Ethernet ports, HDMI hotplug, input, sound "
                "and Web Admin worked. Standalone USB boot and warm restart remain unverified.", True),
         None),
    Test(DUAL, "USB SSD"),
    Test(DUAL, "microSD (Lite)"),
    Test(IO, "eMMC", None,
         Report(877, 7744661564, "The same module and ebd384a2b kernel reached Workspace "
                "after a cold start using the internal USB controller. No Mac, USB drive "
                "or microSD card was connected.")),
    Test(IO, "USB stick"),
    Test(IO, "USB SSD"),
    Test(IO, "microSD (Lite)"),
    Test(IO, "NVMe"),
)

EDITIONS = ("Raspberry Pi OS", "Bare metal")


def with_summary(home):
    start = "        <!-- Hardware summary -->"
    end = "        <!-- End hardware summary -->"
    lines = []
    for edition, field in zip(EDITIONS, ("linux", "bare")):
        names = dict.fromkeys(test.board for test in TESTS
                              if (report := getattr(test, field)) and not report.limited)
        models = [name for name in names if not name.startswith("CM4-")]
        carriers = [name for name in names if name.startswith("CM4-")]
        if carriers:
            models.append("Compute Module 4 on Waveshare " + " or ".join(carriers))
        summary = " and ".join(filter(None, [", ".join(models[:-1]), models[-1]]))
        lines.append(f'        <p class="section__lead"><strong>{edition}</strong> · {escape(summary)}</p>')
    first = home.index(start) + len(start)
    last = home.index(end, first)
    return home[:first] + "\n" + "\n".join(lines) + "\n" + home[last:]


def indicator(status):
    symbol = {"Booted": "✓", "Limited": "!", "Unverified": "?"}[status]
    return f'<span aria-hidden="true" class="lamp lamp--{status.lower()}">{symbol}</span>'


def matrix():
    rows = []
    notes = []
    for test in TESTS:
        board = escape(test.board)
        medium = escape(test.medium)
        cells = []
        reports = []
        for edition, repo, report in zip(EDITIONS, ("previously", "previously-bm"),
                                         (test.linux, test.bare)):
            if report is None:
                cells.append(f'<td aria-label="Unverified"><span class="status">{indicator("Unverified")}'
                             '<span class="result">Unverified</span></span></td>')
                continue
            status = "Limited" if report.limited else "Booted"
            url = f"https://github.com/phranck/{repo}/issues/{report.issue}#issuecomment-{report.comment}"
            label = f"{board}, {medium}, {edition}: {status}. Read test report"
            cells.append(f'<td><a class="status" href="{url}" aria-label="{label}">{indicator(status)}'
                         f'<span class="result">{status}</span></a></td>')
            reports.append(f'<p><a href="{url}">{edition}</a> · {escape(report.result)}</p>')
        rows.append(f'<tr><th scope="row">{board} <small>{medium}</small></th>{"".join(cells)}</tr>')
        if reports:
            notes.append(f'<dt>{board} · {medium}</dt><dd>{"".join(reports)}</dd>')
    return "\n".join(rows), "\n".join(notes)


def page(home, css_stamp):
    """Reuse the home page's stamped assets, navigation and footer."""
    def fragment(start, end):
        first = home.index(start)
        return home[first:home.index(end, first) + len(end)].replace('="site/', '="../site/')

    assets = fragment('<link rel="icon"', '</style>')
    header = fragment('<header class="bar">', '</header>').replace('href="#', 'href="../#')
    header = header.replace("Sections of this page", "Previously").replace(
        'href="../#hardware"', 'href="./" aria-current="page"')
    footer = fragment('<footer class="foot">', '</footer>')
    rows, notes = matrix()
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
<link rel="stylesheet" href="../site/hardware.css?v={css_stamp}">
</head>
<body>
{header}
<main id="top">
  <section class="section section--workspace">
    <div class="measure">
      <div class="section__head">
        <h1>Hardware</h1>
        <p class="section__lead">Follow a check mark or an exclamation mark to its test report.
          The Pi 400 and Pi 500+ are untested.</p>
      </div>
      <div class="window matrix">
        <div class="window__title" id="matrix-title">Previously · Hardware tests</div>
        <table aria-labelledby="matrix-title" aria-describedby="legend">
          <thead><tr><th scope="col">Board and medium</th><th scope="col" aria-label="Raspberry Pi OS"><span class="raspberry">Raspberry </span>Pi OS</th><th scope="col">Bare metal</th></tr></thead>
          <tbody>
{rows}
          </tbody>
        </table>
        <div id="legend">
          <span>{indicator("Booted")} Booted directly</span>
          <span>{indicator("Limited")} Limited test</span>
          <span>{indicator("Unverified")} Unverified</span>
        </div>
      </div>
    </div>
  </section>
  <section class="section">
    <div class="measure">
      <div class="section__head">
        <h2>What we checked</h2>
        <p class="section__lead">A direct boot means the Pi started Previously from the listed
          medium on its own. The notes say how far each test went. A result applies only to
          the build and hardware in that report.</p>
      </div>
      <dl class="reports">
{notes}
      </dl>
      <div class="limits">
        <h3>Which drives count?</h3>
        <p>Both Waveshare carriers used the same CM4 Rev 1.1 with eMMC. Their microSD slots
          require a CM4 Lite. NVMe requires a Pi 5 with an M.2 adapter, a Pi 500+ or the
          IO-BASE-B here. The <a href="https://github.com/phranck/previously-bm/issues/17">bare metal NVMe path</a>
          is still pending. A USB stick result covers neither USB SSDs nor NVMe.</p>
        <p>Question marks mean no verified boot for that combination. Other carriers,
          CM5 and network boot are outside this comparison.</p>
        <h3>USB sticks on the Pi 4 and Pi 5</h3>
        <p>Both boards still need the <a href="https://github.com/phranck/previously/issues/816">Pi OS image check</a>
          without a card, including Workspace, Web Admin and sound. On bare metal, fresh installs
          and upgrades without a card remain open on both boards.</p>
        <p>The <a href="https://github.com/phranck/previously-bm/issues/858#issuecomment-7685532363">bare metal test build from PR 862</a>
          reported USB boot mode on the Pi 5. The later check with the released 0.4.1 kernel ran from microSD.</p>
        <h3>Web Admin</h3>
        <p><a href="https://github.com/phranck/previously-admin">Web Admin</a> runs with either version. On the Pi 4 card,
          <a href="https://github.com/phranck/previously-bm/issues/797#issuecomment-7749853047">BM build b20cface3</a>
          reached Workspace and all 77 files matched Web Admin 1.2.3. On Dual ETH,
          <a href="https://github.com/phranck/previously/issues/826#issuecomment-7732307166">Linux on eMMC</a>
          served the admin through an SSH tunnel. The first splash failed and driver warnings remained.</p>
        <h3>Before you write a CM4 image</h3>
        <p>On IO-BASE-B Rev4, f30dd64b9 stopped at USB startup.
          <a href="https://github.com/phranck/previously-bm/issues/877#issuecomment-7744528054">With ebd384a2b</a>,
          keyboard, mouse, F12, HDMI 0 hotplug, USB sound, Ethernet reconnect and Web Admin worked.
          Use the <a href="https://github.com/phranck/previously-bm/blob/main/docs/getting-started.md#compute-module-4">full BM image from 0.5.0 or later</a>
          for a new installation. A kernel update from 0.4.1 alone misses the USB host setting.</p>
        <p>On Dual ETH, <a href="https://github.com/phranck/previously-bm/issues/564#issuecomment-7735078070">f30dd64b9</a>
          played USB audio despite initialization warnings. The
          <a href="https://github.com/phranck/previously-bm/issues/566">eMMC tests</a> on the board
          stopped at the previews. They did not format the free space. Automatic Ethernet failover and
          <a href="https://github.com/phranck/previously/issues/827">Linux on IO-BASE-B</a> remain unverified.</p>
      </div>
    </div>
  </section>
</main>
{footer}
</body>
</html>
"""
