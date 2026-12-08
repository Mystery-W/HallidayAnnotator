"""Export the implemented surface forms, planned distinctions and original examples as an Excel CSV."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from halliday.common import catalogue
from halliday.message_context import GUARDED, INTEGRATED
from halliday.message_inventory import AMBIGUOUS, BOOK, PAIRS, SUPPLEMENT, expanded

# Each template illustrates just one sense; placeholder expansion is deliberate.
FRAMES = {
    "004":"Only members may vote. {m}, visitors may observe but cannot vote.",
    "005":"Several materials absorb water. {m}, untreated wool absorbs it.",
    "006":"We met in June. {m}, we met on the last evening in May.",
    "007":"The tour starts at noon. {m}, the cafe has moved upstairs.",
    "008":"We disagreed about the fare. {m}, we both reached the station.",
    "009":"The roof needs repairs. {m}, the west slope needs new tiles.",
    "010":"We were discussing fares before the break. {m}, a day ticket costs less.",
    "011":"The door jams and the roof leaks. {m}, the shed needs work.",
    "012":"The store may be closed. {m}, a notice confirms the closure.",
    "013":"The design saves steel. {m}, it reduces noise.",
    "014":"The guard did not see a light. {m} did the driver hear an alarm.",
    "015":"The south hall is bright. {m}, the north hall gets little sun.",
    "016":"We did not buy new chairs. {m}, we repaired the old ones.",
    "017":"Two hinges need oil. {m}, the gate works well.",
    "018":"We could hire a boat. {m}, we could walk along the bank.",
    "019":"The team sealed the box. {m}, it labelled the lid.",
    "020":"The clock struck six. {m}, the gates opened.",
    "021":"The quay is open now. {m}, ships used the old dock.",
    "022":"The parties exchanged three drafts. {m}, they signed the lease.",
    "023":"The bell sounded. {m}, the doors opened.",
    "024":"We planted the bulbs. {m}, shoots appeared.",
    "025":"The crew counted by hand. {m}, they will use a scanner.",
    "026":"The work began on Monday. {m}, the crew installed the pump.",
    "027":"One crew drained the tank. {m}, another cleaned the pipes.",
    "028":"The mechanic arrived at noon. {m}, we had managed with one pump.",
    "029":"A whistle sounded. {m}, the guard raised the flag.",
    "030":"The first crew logged every call. {m}, the second kept a daily register.",
    "031":"The first team built a dam. The second team, {l}, diverted the stream.",
    "032":"They lined the tank. {m}, they kept the water clean.",
    "033":"The line was blocked. {m}, the train could not pass.",
    "034":"The gasket split. {m}, the tank lost pressure.",
    "035":"The receipt proves we paid. {m}, we should keep it.",
    "036":"We wanted to measure the flow. {m}, we installed a gauge.",
    "037":"Suppose the bridge closes. {m}, use the ferry.",
    "038":"Keep a spare key. {m}, you may be locked out.",
    "039":"The journey was long. {m}, everyone arrived on time.",
    "040":"The new dye resists heat. {m}, it meets our specification.",
    "041":"The coating scratches easily. {m}, it meets our specification.",
}
CUSTOM = {
    "to return to":"We set the budget aside. To return to the budget, the roof comes first.",
    "returning to":"We last discussed wages. Returning to wages, the rate rises in June.",
    "and":"The design saves steel. And it reduces noise.",
    "but":"The barn is dry. But the roof of the shed leaks.",
    "yet":"The barn is dry. Yet the cellar is flooded.",
    "for":"Take a coat. For the pass is cold even in June.",
    "here":"We have examined the first claim. Here we turn to the second.",
    "there":"The first trial tested cost. There the older design won.",
    "after all":"We should keep the receipt. After all, it proves we paid.",
    "thus":"The gate was locked. Thus the cart remained inside.",
    "secondly":"First, inspect the wiring. Secondly, test the switch.",
    "rather":"We did not abandon the plan. Rather, we postponed the first trial.",
    "in that respect":"The screen resists scratches. In that respect, it meets our specification.",
}
NEGATIVE = {
    "however":"However warm it gets, the well stays cool.", "still":"The well is still cold.",
    "though":"Though the well is shallow, it is cold.", "for":"We waited for an hour.",
    "at least":"At least nine wells froze.", "that is":"That is my coat.", "i mean":"I mean the blue coat.",
    "here":"Here is the key.", "there":"There are two keys.", "then":"I lived there then.",
    "actually":"Did you actually see it?", "now":"The kettle is boiling now.",
    "briefly":"The motor ran briefly.", "thus":"The rod was thus shaped.",
    "soon":"The bus will arrive soon.", "overall":"The overall cost rose.",
}
ALT = {
    ("thus","N-005"):"Several fibres are absorbent. Thus, cotton takes up water.",
    ("thus","N-032"):"The keeper added straw, thus insulating the tank.",
    ("then","N-033"):"Nobody has a key. We must wait, then.",
    ("then","N-037"):"Suppose the gates close. Then, take the path.",
    ("however","N-039"):"The route was steep. We reached the top, however.",
    ("yet","N-039"):"The route was steep. Yet we reached the top.",
    ("consequently","N-033"):"The road was closed. Consequently, we stayed at home.",
    ("here","N-040"):"We compared the cost of the two plans. Here the older plan has an advantage.",
}


def main() -> None:
    """Create one row per form and reading. Examples illustrate the inventory, not measured performance."""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    cat=catalogue()
    def contains(source,code,form):
        return form in source.get(code,"").split("|")
    with args.output.open("w",encoding="utf-8-sig",newline="") as out:
        writer=csv.writer(out,lineterminator="\n")
        writer.writerow(["标记形式","IFG编号","功能","条目依据","规则处理","位置线索","原创功能例","同形用法对照"])
        for primary,values in expanded().items():
            for form in values.split("|"):
                source=("IFG4 表9-6 本轮增补" if contains(BOOK,primary,form) else "项目本轮补充" if
                        contains(SUPPLEMENT,primary,form) else "项目原词表 discourse_inventory.MESSAGE_MARKERS")
                position=("句首或插入/句末；另允许句中整合" if form in INTEGRATED else
                          "需停顿标点或句末等边界" if form in GUARDED else "句首或有标点的插入/句末；另有局部排除规则")
                for code in dict.fromkeys((primary,*AMBIGUOUS.get(form,()))):
                    primary_reading=code==primary
                    state="默认候选" if primary_reading else "有条件判别" if (form,code) in {
                        ("thus","N-005"),("thus","N-032"),("then","N-037")} else "仅作为备选"
                    example=CUSTOM.get(form) or FRAMES[code[-3:]].format(m=form.capitalize(),l=form)
                    if not primary_reading:
                        source="IFG4 表9-6 多功能读法"
                        example=ALT[form,code]
                    writer.writerow([form,code,cat[code]["zh"],source,state,position,example,NEGATIVE.get(form,"")])
        for tail,(opener,code) in PAIRS.items():
            example=("On the one hand, it saves fuel. On the other hand, it costs time." if opener.startswith("on ")
                     else f"{opener.capitalize()}, wash the jar. {tail.capitalize()}, dry the lid.")
            writer.writerow([opener+" … "+tail,code,cat[code]["zh"],"项目成对构式；IFG4 表9-6 的并列序列与对照类别",
                             "两段跨度", "前导项在回看窗口内，后项有消息边界",example,""])


if __name__=="__main__":
    main()
