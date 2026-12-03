"""Question generation and grading for the three CAI lesson topics."""

import random

TOPICS = {
    "ics": ("Logic Circuit ICs", 20),
    "conversion": ("Number conversion", 20),
    "arithmetic": ("Arithmetic", 20),
    "combined": ("All lessons", 35),
}

CHIPS = {"AND": "7408", "OR": "7432", "NAND": "7400", "NOR": "7402", "NOT": "7404", "XOR": "7486"}


def question(topic, prompt, answer, explanation):
    return {"topic": topic, "prompt": prompt, "answer": str(answer), "explanation": explanation}


def add_choices(items, seed):
    """Attach reproducible answer options, including for older unfinished attempts."""
    rng = random.Random(seed)
    for item in items:
        if "choices" in item:
            continue
        answer = item["answer"]
        if item["topic"] == "ics":
            if answer in (*CHIPS.values(), "7483"):
                alternatives = [chip for chip in (*CHIPS.values(), "7483") if chip != answer]
                choices = [answer, *rng.sample(alternatives, 3)]
            elif answer in ("0", "1"):
                choices = ["0", "1"]
            else:
                alternatives = [str(value) for value in (2, 4, 6, 7, 8, 14, 16) if str(value) != answer]
                choices = [answer, *rng.sample(alternatives, 3)]
        else:
            base = item.get("base")
            if base is None:
                base = 2 if item["topic"] == "arithmetic" else int(item["prompt"].split("to base ")[1].split(".")[0])
            value = int(answer, base)
            alternatives = [value + offset for offset in (-3, -2, -1, 1, 2, 3, 4, 5)
                            if value + offset >= 0]
            choices = [answer, *(format(number, {2: "b", 8: "o", 10: "d", 16: "X"}[base])
                                  for number in rng.sample(alternatives, 3))]
        rng.shuffle(choices)
        item["choices"] = choices
    return items


def ic_questions(rng):
    items = []
    gates = list(CHIPS)
    rng.shuffle(gates)
    for gate in gates:
        items.append(question("ics", f"Which 74xx IC contains {gate} gates?", CHIPS[gate],
                              f"The {CHIPS[gate]} contains {gate} gates."))
    for gate in gates:
        a, b = rng.randrange(2), rng.randrange(2)
        if gate == "NOT":
            output = 1 - a
            prompt = f"What is the output of a 7404 NOT gate when A = {a}? Enter 0 or 1."
        else:
            output = {"AND": a & b, "OR": a | b, "NAND": 1 - (a & b),
                      "NOR": 1 - (a | b), "XOR": a ^ b}[gate]
            prompt = f"What is the output of a {CHIPS[gate]} {gate} gate when A = {a} and B = {b}? Enter 0 or 1."
        items.append(question("ics", prompt, output, f"Apply the {gate} truth-table rule to the given input bits."))
    items.extend([
        question("ics", "How many gates are inside a 7408?", 4, "A 7408 contains four two-input AND gates."),
        question("ics", "How many inverters are inside a 7404?", 6, "A 7404 contains six NOT gates."),
        question("ics", "Which IC is the four-bit binary full adder?", "7483", "The 7483 adds two four-bit inputs with carry."),
        question("ics", "Which pin is VCC on a standard 14-pin 7408?", 14, "Pin 14 is the 5 V supply on the 7408."),
        question("ics", "Which pin is GND on a standard 14-pin 7408?", 7, "Pin 7 is ground on the 7408."),
        question("ics", "How many bits are in one byte?", 8, "One byte contains eight bits."),
        question("ics", "For a two-input AND gate, how many inputs must be 1 to get output 1?", 2,
                 "Both inputs must be 1."),
        question("ics", "What is the output of an XOR gate when its two inputs are equal? Enter 0 or 1.", 0,
                 "XOR is 1 only when the inputs differ."),
    ])
    return items


def conversion_questions(rng):
    items = []
    for index in range(20):
        number = rng.randrange(12, 240)
        source, target = [(10, 2), (2, 10), (10, 8), (8, 10), (10, 16),
                          (16, 10), (2, 8), (8, 2), (2, 16), (16, 2)][index % 10]
        display = format(number, {2: "b", 8: "o", 10: "d", 16: "X"}[source])
        answer = format(number, {2: "b", 8: "o", 10: "d", 16: "X"}[target])
        item = question("conversion", f"Convert {display} from base {source} to base {target}.",
                        answer, f"Both {display} (base {source}) and {answer} (base {target}) equal {number} in decimal.")
        item["base"] = target
        items.append(item)
    return items


def arithmetic_questions(rng):
    items = []
    for index in range(20):
        left, right = rng.randrange(4, 32), rng.randrange(2, 16)
        operation = index % 4
        if operation == 0:
            symbol, result = "+", left + right
        elif operation == 1:
            left = max(left, right)
            symbol, result = "−", left - right
        elif operation == 2:
            right = rng.randrange(2, 8)
            symbol, result = "×", left * right
        else:
            quotient, remainder = divmod(left, right)
            items.append(question("arithmetic", f"In binary, what is the quotient of {left:b} ÷ {right:b}? Enter digits only.",
                                  f"{quotient:b}", f"{left} ÷ {right} = {quotient} remainder {remainder}."))
            continue
        items.append(question("arithmetic", f"Calculate {left:b} {symbol} {right:b} in binary. Enter digits only.",
                              f"{result:b}", f"{left} {symbol} {right} = {result} in decimal, or {result:b} in binary."))
    return items


def make_questions(kind, set_code):
    if kind not in TOPICS or set_code not in "ABC":
        raise ValueError("Unknown quiz or set")
    rng = random.Random(f"{kind}:{set_code}")
    if kind == "combined":
        items = (ic_questions(rng)[:12] + conversion_questions(rng)[:12]
                 + arithmetic_questions(rng)[:11])
    else:
        items = {"ics": ic_questions, "conversion": conversion_questions,
                 "arithmetic": arithmetic_questions}[kind](rng)
    rng.shuffle(items)
    assert len(items) == TOPICS[kind][1]
    return add_choices(items, f"{kind}:{set_code}:choices")


def normalize(answer):
    value = answer.strip().upper()
    return value.lstrip("0") or ("0" if value else "")
