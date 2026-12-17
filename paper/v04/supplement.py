"""Build the empirical supplement from the released task outcomes."""

from reportlab import rl_config
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph

from benchmark.v04.analysis import DATA, MODELS, read, summarize
from benchmark.v041.analysis import read as load_challenge, summarize as summarize_challenge

TARGET = DATA.parents[1]/"output/pdf/code2everything-v04.pdf"
TITLE = "Sensor fusion and controller synthesis across four model configurations"
NAMES = ("GPT-6.3 Astra","GPT-6.2 Astra","DeepSeek V4 Pro","DeepSeek Flash")
INK, DIM, GREEN, RED, LINE = "#152F43","#435767","#006D65","#9B3F1C","#CCD8DD"
W,H = 612,792
X,RIGHT = 55,557


def text(x,y,s,font="Helvetica",size=10,color=INK,right=False):
    c.setFillColor(HexColor(color))
    c.setFont(font,size)
    (c.drawRightString if right else c.drawString)(x,H-y,str(s))


def line(y):
    c.setStrokeColor(HexColor(LINE))
    c.setLineWidth(0.6)
    c.line(X,H-y,RIGHT,H-y)


def para(y,value):
    style = ParagraphStyle("p",fontName="Times-Roman",fontSize=11.6,leading=15.4,textColor=HexColor(INK))
    p = Paragraph(value,style)
    _,h = p.wrap(RIGHT-X,680)
    if y+h>735:
        raise ValueError("Page overflow")
    p.drawOn(c,X,H-y-h)
    return y+h


def heading(y,title):
    text(X,y,title,"Helvetica-Bold",13)
    return y+10


def page(n,section,title):
    text(X,39,"CODE2EVERYTHING   /   "+("V0.4" if n<=4 else "V0.4.1"), "Helvetica-Bold",9,GREEN)
    text(RIGHT,39,section.upper(),"Helvetica-Bold",9,DIM,True)
    line(51)
    text(X,88,title,"Times-Bold",23)
    line(745)
    text(X,763,"Ailing Yu    /    Empirical supplement",size=9,color=DIM)
    text(RIGHT,763,f"{n}    /    6","Helvetica-Bold",9,GREEN,True)


def table(y,labels,rows,cols):
    for i,values in enumerate([labels,*rows]):
        for j,s in enumerate(values):
            text(cols[j],y,s,"Helvetica-Bold" if not i else "Helvetica",9.6,
                 GREEN if not i else INK,j>0)
        line(y+7)
        y+=23
    return y+2


def fraction(row):
    return f"{row['passed']}/{row['n']}"


def results():
    page(1,"01   Experiments","When does a working controller fail?")
    text(X,110,"Ailing Yu","Times-Roman",13)
    y=para(130,"A controller can fail while decoding a recording, planning an action, or inferring the rule "
           "that maps a signal to a response. We separate these demands in three evaluations. The first "
           "asks for a complete Python program. The second asks for a circuit that matches calibration "
           "records. The third varies how the same circuit was measured.")
    y=heading(y+26,"One completed response per task")
    y=para(y,"We evaluated four configurations on 72 held-out prompts each. A task passes only when "
           "every check on all eight inputs passes. Each device in the last column contributes three "
           "correlated observations. Pages 5 and 6 report a further 18-task challenge per configuration.")
    y=table(y+23,["Model","Planning","Synthesis","Matched evidence"],
            [[name,*[fraction(group) for group in s["tracks"].values()]] for name,s in panel],
            [X,292,406,RIGHT])
    y=para(y,"The planning suite reached its ceiling for GPT-6.3 Astra. Both GPT configurations solved "
           "all 18 initial synthesis tasks. We added the matched evidence experiment after observing high "
           "scores. We report every original task and keep each panel separate.")
    y=heading(y+26,"Three planning problems")
    y=para(y,"<b>Diagnosis.</b> Identify a hidden instrument signature when one reading may be wrong. "
           "Find the minimum worst-case fee and count all decision trees meeting it, including branches "
           "whose local cost is higher than necessary.")
    y=para(y+8,"<b>Dispatch.</b> Close a periodic schedule under fuel or resource constraints, price every "
           "forced action, count the optimal schedules and return a canonical witness. Conditions at the "
           "end of a period constrain the next period's first commands.")
    y=para(y+8,"<b>Feedback.</b> Choose actions from the observations so far while a hidden mode persists. "
           "Each mode accumulates its own rewards. A policy must maximize its guarantee across all modes "
           "and count all attainable optimal policy trees.")
    y=para(y+15,"The model sees a written specification. Its program decodes PNG and stereo WAV recordings, "
           "computes a policy and renders an audit image and a sound trace. The measurement concerns "
           "programs that process media. It cannot establish unaided visual or auditory perception.")
    c.showPage()


def matched():
    page(2,"02   Paired evidence","One controller, three ways to measure it")
    y=para(110,"Six new controllers each implement a polynomial on a camera reading <i>v</i>, an acoustic "
           "reading <i>w</i> and a feedback register <i>s</i>. All three inputs are integers from 0 to 6. "
           "The controller updates its register after each measurement.")
    text(108,y+28,"tick(v, w, s) = (a + bv + cw + ds + evw + fws) mod 7","Times-Italic",15,GREEN)
    y=para(y+44,"We check all 343 input triples, independent responses to recordings and recurrent trajectories. "
           "Each device has identical tests, reference code and recordings across conditions. Only the "
           "calibration records in the prompt change.")
    y=heading(y+23,"What the model can observe")
    y=para(y,"<b>Direct.</b> Six exact measurements yield a unique solution. <b>Integral.</b> Each reading "
           "is a weighted sum of three reset experiments modulo seven. Two of twelve readings are wrong. "
           "<b>Threshold.</b> The meter reports only whether the response belongs to a specified set. "
           "Each of three sweeps has ten entries and exactly one inverted bit.")
    y=para(y+9,"We searched all 117,649 coefficient vectors per record and kept only uniquely identifiable "
           "instances. Models had no interpreter to run this search.")
    y=table(y+23,["Model","Direct","Integral","Threshold"],
            [[name,*[fraction(r) for r in s["tracks"]["channels"]["roles"].values()]]
             for name,s in panel],[X,292,414,RIGHT])
    y=heading(y+18,"Which devices changed outcome?")
    y=para(y,"For each model, each three-bit string records a pass (1) or failure (0) on direct, integral "
           "and threshold measurements, in that order. The number in parentheses counts controllers.")
    for name,s in panel:
        patterns=s["tracks"]["channels"]["patterns_direct_integral_threshold"]
        text(X,y+20,name,"Helvetica",10)
        text(RIGHT,y+20,"     ".join(f"{p} ({n})" for p,n in sorted(patterns.items())),"Courier-Bold",10,GREEN,True)
        y+=21
    para(y+14,"Noise, record length and measurement type vary together. With six devices and one response "
         "per condition, we cannot isolate the effect of each change or establish a general model ranking.")
    c.showPage()


def diagnosis():
    page(3,"03   Interpretation","What a failed program tells us")
    y=para(110,"A program must decode eight image tiles and eight blocks of stereo audio before planning. "
           "One coordinate mistake can affect every later step. We replayed all 63 failed planning programs "
           "with additional logging and verified that all original pass and failure labels were preserved.")
    y=heading(y+26,"Planning failures by observable outcome")
    rows=[]
    for name,s in panel:
        group=s["tracks"]["planning"]
        rows.append([name,36-group["passed"],group["affected"],group["truncated"],
                     group["all_inputs"]["evidence"],group["timeouts"]])
    y=table(y+14,["Model","Failed","Errors","Truncated","Decoded","Timeouts"],rows,
               [X,241,306,393,474,RIGHT])
    y=para(y,"Errors count tasks with at least one program error. Truncated counts answers that hit a "
           "generation limit. Decoded counts tasks with all sensor readings correct, including successful "
           "tasks. Timeouts count inputs. These categories can overlap.")
    y=para(y+13,"<b>DeepSeek V4 Pro.</b> Of 36 programs, 18 exited with an error on at least one input. "
           "Of the remaining 18, 16 showed incorrect readings consistent with reading the image axes in "
           "reverse order or traversing the other direction along a diagonal. Two decoded every input "
           "and still failed later checks. A match to an alternative decoder is a diagnostic clue. "
           "Different computations can agree on the same input.")
    y=heading(y+25,"Scope and controls")
    y=para(y,"The six scenarios cover reservoirs, fleet balancing, microgrids, navigation, wildlife "
           "monitoring and stage projection. They share an interface. The controller tracks reuse finite "
           "algebraic families across scenarios. These are synthetic tests on new devices within known "
           "families. They do not constitute six independent demonstrations of real-world transfer.")
    y=para(y+10,"The GPT runs requested medium reasoning effort through Codex CLI. The DeepSeek runs used "
           "temperature zero, thinking disabled and a 12,288-token output cap. All received the same "
           "task-specific text and no tools. Reasoning budgets differ. API aliases can change over time. "
           "The results describe the tested configurations.")
    y=para(y+10,"We ran a reference, a blank submission and a deliberately incomplete program on every "
           "task. We also tested the small planning problems by independent enumeration. Models and "
           "analysis tools were used in task development and reporting, which can introduce bias.")
    y=para(y+14,"<b>Reproduction.</b> The public release contains the development tasks, generator, "
           "scoring code, anonymized outcomes and diagnostic counts. Private recordings and responses "
           "remain local. Run <font name='Courier' size='10'>make v04-analysis</font> from the repository.")
    text(X,y+17,"github.com/ErinYu/code-to-everything","Helvetica-Bold",10,GREEN)
    c.linkURL("https://github.com/ErinYu/code-to-everything",(X,H-y-21,X+207,H-y-5))
    c.showPage()


def inference():
    page(4,"04   Inference conditions","Changing the inference conditions")
    y=para(110,"After the first runs, we repeated all 18 matched prompts on both DeepSeek models with high "
           "reasoning effort and no temperature setting. The 12,288-token cap, tool restriction, compiler and "
           "checks stayed fixed. We report these responses separately.")
    y=heading(y+26,"Same 18 prompts, two additional configurations")
    rows=[]
    for name,model in zip(NAMES[2:],MODELS[2:]):
        a=summary[model]["tracks"]["channels"]
        b=extra[model]["tracks"]["channels"]
        rows.append([name,fraction(a),fraction(b),b["truncated"],b["affected"]])
    y=table(y+15,["Model","Off","High","At cap (high)","Errors (high)"],rows,
            [X,250,330,435,RIGHT])
    y=para(y,"All 20 capped responses ended without any source text. These same tasks account for all "
           "20 error entries because the evaluator received no expression. Of the other 16 responses, "
           "14 passed. This conditional count excludes the hardest-to-complete responses and cannot "
           "replace the fixed-denominator rates.")
    y=heading(y+25,"Reported output tokens, median over six devices")
    rows=[]
    for name,s in panel+[(NAMES[i]+" (high)",extra[MODELS[i]]) for i in (2,3)]:
        row = [f"{v['median_output_tokens']:,g}" for v in s["tracks"]["channels"]["roles"].values()]
        rows.append([name,*row])
    y=table(y+13,["Configuration","Direct","Integral","Threshold"],rows,[X,314,423,RIGHT])
    y=para(y,"For GPT-6.3 Astra, the median rose from 229 tokens on direct measurements to 19,488.5 on "
           "threshold measurements. Passes fell from six to three. Output totals include reasoning where "
           "reported. Tokenizers and accounting conventions differ across providers, so these figures "
           "cannot establish equal compute, cost or latency.")
    y=heading(y+25,"What a solver can do with an interpreter")
    para(y,"A baseline used only the family and calibration records to search for a law consistent with "
         "the stated errors. Its programs passed all 108 public and 36 held-out controller prompts. We "
         "did not measure how often a model with tools would independently implement that search.")
    c.showPage()


def routing():
    page(5,"05   Independent challenge","When the audio arrives out of order")
    y=para(110,"After the planning experiment, we introduced 18 new devices. Each camera tile must be "
           "paired with one of eight physical audio blocks. The installation reads a routing table from "
           "the submitted source before the program starts. The program then uses that same wiring to "
           "align the streams. A wrong table can change both the plan and the rendered outputs.")
    y=heading(y+25,"Task mix fixed before collecting responses")
    y=para(y,"We fixed the manifest, score and 6:12 mix locally after seeing the earlier panels. Each of "
           "the six settings has one installation per planning objective. Each objective has two exact "
           "and four noisy calibrations. The devices differ across conditions. We kept the four original "
           "inference configurations and the 20-second limit per input.")
    y=para(y+10,"<b>Exact.</b> Four direct connections and additional group counts determine the mapping. "
           "<b>Noisy.</b> A detector reports the parity of the number of connections between two sets "
           "of ports. Each of three ten-reading sweeps contains exactly one inverted bit. Both conditions "
           "admit exactly one permutation.")
    y=table(y+23,["Model","Exact","Noisy","Overall","Pass rate"],
            [[name,fraction(s["tiers"]["partial"]),fraction(s["tiers"]["phase"]),
              fraction(s["total"]),f"{s['total']['rate']:.1%}"] for name,s in challenge],
            [X,261,349,453,RIGHT])
    a=challenge[0][1]["total"]
    status="inside" if .30<=a["rate"]<=.50 else "outside"
    y=para(y,f"GPT-6.3 Astra passed {fraction(a)} tasks, {status} the 30-50% challenge target. "
           "One task changes the rate by 5.6 percentage points. Across both studies it passed 78 of 90 "
           "prompts (86.7%). This descriptive total remains above the target. The challenge design "
           "depended on results from the earlier 72 prompts.")
    y=heading(y+25,"Independent checks")
    y=para(y,"We enumerated all 40,320 permutations for each of 54 development tasks and 18 held-out "
           "tasks. The two splits share no routing table. For all 576 inputs, physically rearranging the "
           "audio blocks before using the original decoder reproduced the reference readings. Every task "
           "had at least one input on which using the original recording order gave different readings.")
    n=sum(s["total"]["timeouts"] for _,s in challenge)
    para(y+12,f"Across 576 first-response evaluations of individual inputs, {n} hit the program execution "
         "limit. Both programs also failed on all seven other inputs. Generation limits are separate from "
         "execution timeouts. We retain incomplete responses.")
    c.showPage()


def intervention():
    page(6,"06   Error analysis","What changes if we fix the wiring?")
    y=para(110,"We inspected each syntax tree. For every valid but incorrect permutation, we replaced "
           "only the routing literal in a copy of the source and reran all eight inputs. The model "
           "received no feedback. Original scores are unchanged.")
    y=heading(y+25,"Original programs and recoveries")
    y=para(y,"Each square represents a task, grouped by outcome. Dark green records an original pass. "
           "Light green records a failure that passed after replacement. Gray includes all other failures.")
    y+=21
    for name,s in challenge:
        t=s["total"]
        text(X,y+9,name,"Helvetica",10)
        for i in range(t["n"]):
            shade=GREEN if i<t["passed"] else "#78C9B7" if i<t["passed"]+t["recovered"] else "#DDE5E9"
            c.setFillColor(HexColor(shade))
            c.rect(177+i*17,H-y-11,13,13,fill=1,stroke=0)
        text(RIGHT,y+9,f"{t['passed']} + {t['recovered']} of {t['n']}","Helvetica-Bold",10,INK,True)
        y+=25
    y=table(y+15,["Model","Correct","Invalid","Wrong","Recovered","Boot only"],
            [[name,*[s["total"][k] for k in ("correct","missing","wrong","recovered","runtime_only")]]
             for name,s in challenge],[X,235,302,371,469,RIGHT])
    y=para(y,"Correct, invalid and wrong classify the original literal. Invalid includes missing and "
           "unparseable assignments. Recovered counts programs in the wrong column that passed after "
           "replacement. Boot only counts failures that already passed every runtime check before "
           "replacement. These last two columns may overlap.")
    y=heading(y+25,"How far does the explanation go?")
    t=[s["total"] for _,s in challenge]
    n=sum(x["wrong"] for x in t)
    passed=sum(x["recovered"] for x in t)
    y=para(y,f"Replacing the literal recovered {passed} of {n} eligible programs. All 21 GPT failures "
           "already produced correct outputs for every input. A program can recompute the wiring "
           "at runtime even when its startup table is wrong. This explains how the intervention can "
           "fix deployment without changing the rendered output.")
    y=para(y+10,"A solver with an interpreter could search the finite space directly. These no-tool "
           "results do not measure tool use, second attempts or training effects.")
    para(y+10,"<b>Reproduction.</b> See <font name='Courier' size='10'>docs/harbor-v041.md</font> "
         "and run <font name='Courier' size='10'>make v041-analysis</font>.")
    c.showPage()


if __name__=="__main__":
    summary = summarize(read())
    extra = summarize(read(DATA/"thinking.csv"),True)
    panel = list(zip(NAMES,summary.values()))
    challenge=list(zip(NAMES,summarize_challenge(load_challenge()).values()))
    TARGET.parent.mkdir(parents=True,exist_ok=True)
    rl_config.useA85 = False
    c = Canvas(str(TARGET),pagesize=(W,H),invariant=1,pageCompression=1)
    c.setTitle(TITLE)
    c.setAuthor("Ailing Yu")
    results()
    matched()
    diagnosis()
    inference()
    routing()
    intervention()
    c.save()
