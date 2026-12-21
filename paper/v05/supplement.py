"""Typeset the v0.5 research supplement with vector figures and audited CSV results."""

from pathlib import Path

from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from .analysis import analyze

OUT = Path(__file__).resolve().parents[2] / "output/pdf/code2everything-v05.pdf"
TITLE = "How Many Python Actions Does It Take to Reconstruct an Audiovisual Rack?"
REPO = "https://github.com/ErinYu/code-to-everything"
INK = "#153348"
TEAL = "#026B63"
RUST = "#A44422"
DIM = "#465F70"
RULE = "#B9CDD2"
WASH = "#ECF5F4"
W, H = 612, 792
X, R = 52, 560
S, B, T, TB = "Helvetica", "Helvetica-Bold", "Times-Roman", "Times-Bold"


class Page:
    def __init__(self, c, n, section):
        self.c = c
        self.label(X, 37, "CODE2EVERYTHING    /    V0.5", B, 9, TEAL)
        self.label(R, 37, section.upper(), B, 9, DIM, "right")
        self.line(49)
        self.line(742)
        self.label(X, 761, "AILING YU    /    EMPIRICAL SUPPLEMENT", B, 8, DIM)
        self.label(R, 761, f"{n:02d}    /    05", B, 8, DIM, "right")
        c.bookmarkPage(str(n))
        c.addOutlineEntry(section, str(n))
        self.y = 70

    def label(self, x, y, value, font=S, size=10, color=INK, align="left"):
        value = str(value)
        width = stringWidth(value, font, size)
        left = x - {"left": 0, "right": width, "center": width / 2}[align]
        if left < X - 1 or left + width > R + 1 or y > 768:
            raise ValueError((value, left, width, y))
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        self.c.drawString(left, H - y, value)

    def line(self, y, x=X, r=R, color=RULE):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(0.65)
        self.c.line(x, H - y, r, H - y)

    def rect(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def title(self, value, size=24):
        self.label(X, self.y + size - 3, value, TB, size)
        self.y += size + 13

    def section(self, value):
        self.y += 7
        self.label(X, self.y + 10, value, B, 12, TEAL)
        self.y += 19

    def para(self, value, *, small=False, gap=10):
        style = ParagraphStyle(
            "body",
            fontName=S if small else T,
            fontSize=9.2 if small else 11.7,
            leading=12.9 if small else 15.7,
            textColor=HexColor(DIM if small else INK),
        )
        block = Paragraph(value, style)
        _, height = block.wrap(R - X, 640)
        block.drawOn(self.c, X, H - self.y - height)
        self.y += height + gap

    def table(self, headers, rows, positions, step=22, size=9.5, highlight=()):
        y = self.y + 14
        for j, (cell, x) in enumerate(zip(headers, positions, strict=True)):
            self.label(x, y, cell, B, 8.5, DIM, "right" if j else "left")
        self.line(y + 7)
        for i, row in enumerate(rows):
            y += step
            if i in highlight:
                self.rect(X, y - step + 8, R - X, step - 1, WASH)
            for j, (cell, x) in enumerate(zip(row, positions, strict=True)):
                self.label(
                    x,
                    y,
                    cell,
                    B if i in highlight else S,
                    size,
                    TEAL if i in highlight else INK,
                    "right" if j else "left",
                )
            self.line(y + 7)
        self.y = y + 17

    def finish(self):
        if self.y > 743:
            raise ValueError(f"Body overflow at {self.y:.1f}")
        print(self.c.getPageNumber(), round(self.y, 1))
        self.c.showPage()


def cover(c, d):
    p = Page(c, 1, "Study overview")
    p.label(X, 97, "How Many Python Actions Does It Take", TB, 27)
    p.label(X, 128, "to Reconstruct an Audiovisual Rack?", TB, 27)
    p.label(X, 155, "Ailing Yu", B, 12, TEAL)
    p.label(R, 155, "Research draft    /    December 2026", S, 10, DIM, "right")
    p.y = 176
    a, z = d["conditions"][0], d["conditions"][4]
    q = d["paired"]
    p.para(
        f"<b>Abstract.</b> A model receives recordings of a signal-processing rack and writes a program for its individual boards. We compare two interaction budgets on the same {a['n']} installations. GPT-6.3 Astra passed {a['passed']} with up to two Python actions and {z['passed']} with up to six. The longer sessions solved every installation solved under the shorter allowance. On {q['no_file_before_gain']} of the {q['gains']} additional successes, the short session had produced no submission. The main difference was whether a program reached the grader."
    )
    p.section("One device per column")
    records = q["pairs"]
    y = p.y
    for start, length, name in [
        (0, 4, "Other"),
        (4, 8, "Inverse pairs"),
        (12, 12, "Detached audio and video"),
    ]:
        x = 128 + 15 * start
        p.label(x + 7.5 * length, y + 11, name, B, 8.4, DIM, "center")
        p.line(y + 17, x + 2, x + 15 * length - 2)
    for i, (name, field, score) in enumerate([("2 actions", "short", a), ("6 actions", "long", z)]):
        top = y + 30 + i * 31
        p.label(X, top + 9, name, B, 10)
        for j, item in enumerate(records):
            x = 130 + j * 15
            if item[field]:
                p.rect(x, top, 11, 11, TEAL if item["short"] else RUST)
            else:
                p.rect(x, top, 11, 11, "#DEE8EA")
        p.label(R, top + 9, f"{score['passed']}/24", B, 11, INK, "right")
    p.y = y + 87
    p.para(
        "<b>Figure 1.</b> Teal marks a pass at both budgets. Rust marks a pass only at six actions. Gray marks a failure. Each session started from scratch with the same device evidence.",
        small=True,
    )
    p.section("What the target means")
    p.para(
        f"The benchmark aimed for 30% to 50% success. The two-action rate was <b>{a['rate']:.1%}</b>. Excluding the one interrupted final script gives 11/23 (47.8%). Giving it full credit would yield 12/24 (50.0%). The six-action rate was <b>{z['rate']:.1%}</b> with no timeouts. Difficulty therefore depends on the interaction protocol."
    )
    p.section("Study design")
    p.para(
        "The public set contains 152 tasks across 38 settings. We chose the mix and budgets during a 40-episode pilot study, before the two-action pilot finished. Only the two- and six-action pilots shared devices. We froze 24 new installations from 12 settings, emphasizing inverse transforms and detached recordings."
    )
    p.para(
        "Four configurations first ran with two actions. GPT-6.3 also ran the six-action control. We later evaluated Claude and Gemini on the same 24 devices. We report the two collections separately, including missing files and responses truncated during generation."
    )
    p.para(
        "This supplement extends the Code2Everything study of inference and execution. The task uses synthetic audiovisual signals and a restricted instruction set. The comparisons are descriptive.",
        small=True,
    )
    p.finish()


def methods(c, d):
    p = Page(c, 2, "Task and evaluation")
    p.title("Recovering a program from recordings")
    p.para(
        "A venue has recorded combinations of three or four boards. If a technician removes the middle board, a stored recording of the full chain cannot supply the new output. A solver must recover how each board maps sources, local clocks and levels before the technician changes the wiring."
    )
    p.section("One row of the deployed program")
    p.para(
        "A trial has 11 ticks. Each tick carries 48 color components from a 4 by 4 RGB tile and 16 samples from eight stereo pairs. All channels use five levels. Each board assigns its 64 input ports to distinct outputs. A row picks input i, applies a local clock and renames levels through a table u."
    )
    p.rect(X, p.y, R - X, 48, WASH)
    p.label(
        (X + R) / 2,
        p.y + 20,
        "output[j, t] = u[ input[i, (a t + b) mod 11] ]",
        TB,
        14,
        TEAL,
        "center",
    )
    p.label(
        (X + R) / 2,
        p.y + 37,
        "a = 1 to 10     /     b = 0 to 10     /     u permutes levels 0 to 4",
        S,
        9.5,
        DIM,
        "center",
    )
    p.y += 59
    p.para(
        "For example, a red component routed from stereo port 48 with a = 2 and b = 3 reads tick 7 at output tick 2. Changing only the microphone signal can change the image. The program must maintain this coupling when boards run alone, in new chains or with feedback."
    )
    p.section("A deliberately difficult mix")
    p.table(
        ["Calibration setting", "Devices", "2 actions", "6 actions"],
        [
            (
                name,
                n,
                *[r["passes_by_stratum"][i] for r in (d["conditions"][0], d["conditions"][4])],
            )
            for i, (name, n) in enumerate(
                [
                    ("Other reference settings", 4),
                    ("Inverse transforms on paired takes", 8),
                    ("Independently shuffled audio and video", 12),
                ]
            )
        ],
        [X + 4, 366, 467, R - 4],
    )
    p.para(
        "<b>Table 1.</b> GPT-6.3 strict passes by device group. The last group adds detached media and a per-port indicator fault to the inverse-transform setting.",
        small=True,
    )
    p.para(
        "The difficult recordings pool takes from two routes. Adjacent trials use mutually inverse clock and level transforms. A separate sensor reveals whether several returns agree on membership in a two-level band. It omits the direction of the vote. The generator rejects draws whose board programs it cannot uniquely recover using its known route decomposition."
    )
    p.section("Execution and scoring")
    p.para(
        "The solver reads PNG and WAV files through an offline Python sandbox. One action runs a script with NumPy and Pillow on one CPU and 1 GiB of memory. Files persist between actions. The next prompt includes prior scripts, output and a public consistency check. A fit stops the episode early."
    )
    p.para(
        "One frozen JSON program faces nine unseen deployments. All RGB, stereo PCM and delayed feedback comparisons must match exactly. These 27 correlated checks produce one binary result per installation. The model never sees deployment feedback during the episode."
    )
    p.finish()


def comparison(c, d):
    p = Page(c, 3, "Paired results")
    p.title("Where the nine additional passes came from")
    q = d["paired"]
    p.para(
        f"We matched episodes by setting and device number. Of 24 installations, {q['both']} passed in both sessions, {q['gains']} passed only with six actions, {q['losses']} passed only with two, and {q['neither']} failed in both. The paired difference was 37.5 percentage points. Every installation contributes once."
    )
    groups = {}
    for row in q["pairs"]:
        groups.setdefault(row["family"], []).append(row)
    data = []
    for f, rows in groups.items():
        gains = [r for r in rows if r["long"] and not r["short"]]
        data.append(
            (
                f,
                len(rows),
                sum(r["short"] for r in rows),
                sum(r["long"] for r in rows),
                len(gains),
                ", ".join(str(r["actions"]) for r in gains) or "-",
            )
        )
    data.append(
        ("Total", len(q["pairs"]), q["both"] + q["losses"], q["both"] + q["gains"], q["gains"], "")
    )
    p.table(
        ["Setting", "Devices", "2 actions", "6 actions", "Gains", "Actions at fit"],
        data,
        [X + 4, 203, 285, 365, 434, R - 4],
        step=18.5,
        size=9.25,
        highlight=(12,),
    )
    p.para(
        "<b>Table 2.</b> The final column gives the number of actions used on each newly solved device. One fit first appeared at action four, four at action five and four at action six. Separate sessions can choose different strategies from the start.",
        small=True,
    )
    p.section("Submission and correctness")
    p.para(
        "With two actions the model produced 12 valid programs. Eleven passed. With six it produced 22 valid programs, of which 20 passed. Eight newly solved devices had no short-session file. On the remaining one, aircheck, the shorter session submitted a valid program that failed calibration. These counts locate the difference at the submission stage. They do not identify which feedback changed a particular decision."
    )
    a, z = d["conditions"][0], d["conditions"][4]
    p.section("Output length and sensitivity")
    p.para(
        f"Six-action sessions used fewer reported output tokens on {q['fewer_tokens']} of 24 installations, including {q['fewer_tokens_on_gains']} of the nine new passes. The medians were {a['median_output']:,.0f} with two actions and {z['median_output']:,.1f} with six. The median within-device change was {q['paired_median_change']:,.1f} tokens. Input history and tool execution also consume resources, so these data do not establish a cost saving."
    )
    sensitivity = q["leave_one_family_out"].values()
    p.para(
        f"Removing one setting at a time leaves a gain of {min(sensitivity) * 100:.1f} to {max(sensitivity) * 100:.1f} percentage points. This is a sensitivity check on the observed mix. One episode per condition cannot estimate repeatability.",
        small=True,
    )
    p.finish()


def panel(c, d):
    p = Page(c, 4, "Model comparison")
    p.title("Six models on the same installations")
    p.para(
        "The original comparison contains four two-action configurations and a separate GPT-6.3 control. Two additional providers ran later under the two-action protocol. They received the same media, instructions and feedback interface. The follow-up adds model coverage but no new independent installations."
    )

    def table_row(r):
        return (
            r["name"],
            r["limit"],
            r["submitted"],
            r["valid"],
            r["calibrated"],
            f"{r['passed']}/{r['n']}",
            f"{r['rate']:.1%}",
        )

    headers = ["Configuration", "Limit", "File", "Valid", "Fit", "Pass", "Rate"]
    pos = [X + 4, 240, 292, 345, 397, 469, R - 4]
    p.section("Original panel")
    p.table(headers, [table_row(r) for r in d["conditions"][:5]], pos, step=22, highlight=(0, 4))
    p.section("Follow-up on the frozen panel")
    p.table(headers, [table_row(r) for r in d["conditions"][5:]], pos, step=22)
    p.para(
        "<b>Table 3.</b> Limit counts Python actions. File counts nonempty submissions. Valid counts programs accepted by the schema. Fit counts those passing the public checker. Pass requires all 27 hidden checks. Every rate uses all 24 devices.",
        small=True,
    )
    p.section("Calibration and deployment")
    a = d["calibration"]["original"]
    b = d["calibration"]["followup"]
    later = (
        f"None of the other {b['missed']} valid programs passed."
        if b["missed"]
        else "All valid programs in this group fit the public checks."
    )
    p.para(
        f"The first {a['episodes']} episodes yielded {a['submitted']} files and {a['valid']} valid programs. All {a['calibrated']} public fits passed deployment. The other {a['missed']} valid programs failed. The {b['episodes']} later episodes yielded {b['valid']} valid programs. The sole public fit passed deployment. {later}"
    )
    p.para(
        "Agreement is plausible when the observations identify a unique program. In some settings the checker tests only necessary conditions on interference. Weaker observations could break the agreement."
    )
    p.section("Response diagnostics and comparison limits")
    claude, gemini = d["later_actions"].values()
    p.para(
        f"The Claude endpoint returned only an empty dictionary on {claude['second_empty_dict']} of {claude['second_actions']} second actions. The expression runs but writes no file. The logs cannot attribute this to the model or the serving layer. Gemini reported a length stop on {gemini['second_capped']} of {gemini['second_actions']} second actions. We counted these replies as received."
    )
    p.para(
        "GPT used medium reasoning effort and DeepSeek used high effort. The two later providers used their defaults. We requested 32,768 output tokens per action from DeepSeek, Claude and Gemini. Token accounting differs. We did not match compute.",
        small=True,
    )
    p.finish()


def diagnostics(c, d):
    p = Page(c, 5, "Diagnostics and scope")
    p.title("When a response ends before the code")
    p.para(
        "A model can exhaust its generation allowance before producing executable text. A different failure occurs when a completed Python script exceeds its execution window. We count these events separately and keep the original episode outcomes fixed."
    )
    p.section("Truncated DeepSeek responses")
    vals = list(d["deepseek"].values())
    p.table(
        ["Model", "Actions", "Capped", "Devices hit", "65k capped", "65k passes"],
        [
            (
                name,
                r["actions"],
                r["capped_actions"],
                str(r["affected_episodes"]) + "/24",
                str(r["probe_capped"]) + "/4",
                str(r["probe_passed"]) + "/4",
            )
            for name, r in zip(("V4 Pro", "Flash"), vals)
        ],
        [X + 4, 198, 273, 365, 466, R - 4],
    )
    p.para(
        "<b>Table 4.</b> Each capped action spent all 32,768 completion tokens on reasoning and returned no Python. The extended probe sampled a new final response on four previously truncated prompts per model with up to 65,536 tokens.",
        small=True,
    )
    p.para(
        "V4 Pro reached the cap twice on the first palindrome device. Its 23 capped actions therefore affected 22 installations. Flash reached the cap once on 23 installations. The four selected probes per model are a diagnostic of these failures. They cannot establish performance under a larger allowance across all devices."
    )
    p.section("Formatting and execution")
    p.para(
        "Ten first actions from Flash contained trailing tool markup. Removing the literal suffix let eight scripts execute successfully. Replaying saved scripts added no passes. The second script still reflected feedback from the original session. A new interaction after the cleanup could yield a different result."
    )
    p.para(
        "Three original final scripts reached the 900-second watchdog. We ran the same code again for up to 3,600 seconds. One GPT-6.2 process was killed. One script from each two-action GPT configuration still exceeded the window. The frozen policy left interruptions unscored. The release counted the two unresolved cases as failures and flagged them separately. Page 1 shows the GPT-6.3 sensitivity analysis."
    )
    p.para(
        "In the later comparison, Gemini also exceeded both windows on one inverse-pair device. It passed 1/23 (4.3%) under the frozen policy and 1/24 (4.2%) under the release convention in Table 3. The three unresolved cases have no final submission.",
        small=True,
    )
    p.section("What this study can establish")
    p.para(
        "The panel samples new instances of known generators. It tests reconstruction from symbolic audiovisual signals. It cannot establish transfer to unseen domains, natural media understanding or the effects of training with feedback. A future test of robustness under six actions needs fresh devices and a protocol chosen before seeing their outcomes."
    )
    p.line(p.y + 2)
    p.y += 14
    p.para(
        f"<b>Data and code.</b> <link href='{REPO}/tree/main/data/v0.5' color='{TEAL}'>Public records</link> / <link href='{REPO}/blob/main/docs/harbor-v05.md' color='{TEAL}'>Protocol</link> / <link href='{REPO}/tree/main/paper/v05' color='{TEAL}'>Analysis and PDF source</link>. The original freeze is f71aeea. The follow-up freeze is bd45d51. The study builds on <i>Separating Inference from Execution in Audiovisual Code Generation</i>. AI tools assisted with implementation, experiments and writing.",
        small=True,
    )
    p.finish()


def build():
    rl_config.useA85 = False
    d = analyze()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(OUT), pagesize=(W, H), invariant=1, pageCompression=1)
    c.setTitle(TITLE)
    c.setAuthor("Ailing Yu")
    c.setSubject("Code2Everything v0.5. Paired evaluations of executable audiovisual programs.")
    for page in (cover, methods, comparison, panel, diagnostics):
        page(c, d)
    c.save()


if __name__ == "__main__":
    build()
