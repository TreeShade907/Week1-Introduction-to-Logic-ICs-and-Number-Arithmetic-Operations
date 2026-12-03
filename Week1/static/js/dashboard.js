"use strict";

const DIGITS = "0123456789ABCDEF";
const BASES = [2, 8, 10, 16];
const NAMES = { 2: "Binary", 8: "Octal", 10: "Decimal", 16: "Hexadecimal" };

function parseValue(input, base) {
  let value = input.trim().toUpperCase();
  let negative = false;
  if (value.startsWith("-")) {
    negative = true;
    value = value.slice(1);
  }
  if (!value) throw new Error("Enter a number to continue.");

  let result = 0n;
  const radix = BigInt(base);
  for (const character of value) {
    const digit = DIGITS.indexOf(character);
    if (digit < 0 || digit >= base) {
      throw new Error(`“${character}” is not a valid digit in base ${base}.`);
    }
    result = result * radix + BigInt(digit);
  }
  return negative ? -result : result;
}

function formatValue(value, base) {
  return value.toString(base).toUpperCase();
}

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

function baseRows(value) {
  return BASES.map(base =>
    `<tr><th scope="row">${NAMES[base]}</th><td class="mono">${escapeHTML(formatValue(value, base))}</td></tr>`
  ).join("");
}

function render(targetId, markup) {
  document.getElementById(targetId).innerHTML = markup;
}

function showError(targetId, error) {
  render(targetId, `<p class="err" role="alert">${escapeHTML(error.message)}</p>`);
}

function convertNumber() {
  const input = document.getElementById("cv").value;
  if (!input.trim()) {
    render("cout", "");
    return;
  }
  try {
    const base = Number(document.getElementById("cb").value);
    const result = parseValue(input, base);
    render("cout", `<div class="result-heading">Equivalent values</div><div class="scroll"><table aria-label="Converted values"><tbody>${baseRows(result)}</tbody></table></div>`);
  } catch (error) {
    showError("cout", error);
  }
}

function calculate() {
  const first = document.getElementById("a1").value;
  const second = document.getElementById("a2").value;
  if (!first.trim() && !second.trim()) {
    render("aout", "");
    return;
  }

  const base = Number(document.getElementById("ab").value);
  const operation = document.getElementById("ao").value;
  try {
    const left = parseValue(first, base);
    const right = parseValue(second, base);
    let resultMarkup;

    if (operation === "/") {
      if (right === 0n) throw new Error("Division by zero is undefined. Enter a non-zero second value.");
      const quotient = left / right;
      const remainder = left % right;
      resultMarkup = `<div class="out">Quotient: ${escapeHTML(formatValue(quotient, base))}<br>Remainder: ${escapeHTML(formatValue(remainder, base))}<br><span>All values are expressed in base ${base}.</span></div><h3>Quotient in every supported base</h3><div class="scroll"><table aria-label="Quotient in other bases"><tbody>${baseRows(quotient)}</tbody></table></div>`;
    } else {
      const result = operation === "+" ? left + right : operation === "-" ? left - right : left * right;
      resultMarkup = `<div class="out">${escapeHTML(formatValue(left, base))} ${operation} ${escapeHTML(formatValue(right, base))} = <strong>${escapeHTML(formatValue(result, base))}</strong><br><span>Result shown in base ${base}.</span></div><h3>Your result in every supported base</h3><div class="scroll"><table aria-label="Calculation result in other bases"><tbody>${baseRows(result)}</tbody></table></div>`;
    }
    render("aout", resultMarkup);
  } catch (error) {
    showError("aout", error);
  }
}

function activateTab(button) {
  const selected = button.dataset.tab;
  document.querySelectorAll("[data-tab]").forEach(tab => {
    const active = tab === button;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
  });
  ["ics", "conv", "arith", "quizzes"].forEach(id => {
    document.getElementById(id).hidden = id !== selected;
  });
}

const CHIP_PINS = {
  "7408": { gate: "AND", pins: ["1A", "1B", "1Y", "2A", "2B", "2Y", "GND", "3Y", "3A", "3B", "4Y", "4A", "4B", "VCC"], groups: [[1, 2, 3], [4, 5, 6], [9, 10, 8], [12, 13, 11]] },
  "7400": { gate: "NAND", pins: ["1A", "1B", "1Y", "2A", "2B", "2Y", "GND", "3Y", "3A", "3B", "4Y", "4A", "4B", "VCC"], groups: [[1, 2, 3], [4, 5, 6], [9, 10, 8], [12, 13, 11]] },
  "7432": { gate: "OR", pins: ["1A", "1B", "1Y", "2A", "2B", "2Y", "GND", "3Y", "3A", "3B", "4Y", "4A", "4B", "VCC"], groups: [[1, 2, 3], [4, 5, 6], [9, 10, 8], [12, 13, 11]] },
  "7486": { gate: "XOR", pins: ["1A", "1B", "1Y", "2A", "2B", "2Y", "GND", "3Y", "3A", "3B", "4Y", "4A", "4B", "VCC"], groups: [[1, 2, 3], [4, 5, 6], [9, 10, 8], [12, 13, 11]] },
  "7402": { gate: "NOR", pins: ["1Y", "1A", "1B", "2Y", "2A", "2B", "GND", "3A", "3B", "3Y", "4A", "4B", "4Y", "VCC"], groups: [[2, 3, 1], [5, 6, 4], [8, 9, 10], [11, 12, 13]] },
  "7404": { gate: "NOT", pins: ["1A", "1Y", "2A", "2Y", "3A", "3Y", "GND", "4Y", "4A", "5Y", "5A", "6Y", "6A", "VCC"], groups: [[1, 2], [3, 4], [5, 6], [9, 8], [11, 10], [13, 12]] },
  "7483": { gate: "ADDER", pins: ["A4", "Σ3", "A3", "B3", "VCC", "Σ2", "B2", "A2", "Σ1", "A1", "B1", "GND", "C0", "C4", "Σ4", "B4"], groups: [[1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16]] }
};

let chipA = 0;
let chipB = 0;
let selectedChipPin = 1;

function gateResult(gate, a, b) {
  return { AND: a & b, OR: a | b, NAND: 1 - (a & b), NOR: 1 - (a | b),
    XOR: a ^ b, NOT: 1 - a }[gate];
}

function updateChip() {
  const device = document.getElementById("chip-device").value;
  const chip = CHIP_PINS[device];
  const count = chip.pins.length;
  const group = chip.groups.find(pins => pins.includes(selectedChipPin));
  document.getElementById("chip-label").textContent = device;
  document.getElementById("chip-function").textContent = chip.gate;
  document.getElementById("chip-description").textContent = device === "7483"
    ? "4-bit full adder · 16-pin DIP" : `${chip.groups.length} ${chip.gate} gates · 14-pin DIP`;
  for (const [side, numbers] of [["left", Array.from({ length: count / 2 }, (_, i) => i + 1)],
    ["right", Array.from({ length: count / 2 }, (_, i) => count - i)]]) {
    const container = document.getElementById(`chip-${side}`);
    container.replaceChildren();
    container.style.gridTemplateRows = `repeat(${count / 2}, minmax(30px, 1fr))`;
    for (const number of numbers) {
      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = "chip-pin";
      if (group?.includes(number)) pin.classList.add("related");
      if (number === selectedChipPin) pin.classList.add("selected");
      pin.textContent = `${number}  ${chip.pins[number - 1]}`;
      pin.setAttribute("aria-label", `Pin ${number}, ${chip.pins[number - 1]}`);
      pin.addEventListener("click", () => { selectedChipPin = number; updateChip(); });
      container.append(pin);
    }
  }
  document.getElementById("selected-pin").textContent = `Pin ${selectedChipPin} · ${chip.pins[selectedChipPin - 1]}`;
  document.getElementById("pin-path").textContent = group
    ? (device === "7483" ? "Adder signals: A1–A4 and B1–B4, carry in C0, sums Σ1–Σ4, carry out C4."
      : `Gate ${chip.groups.indexOf(group) + 1}: ${group.slice(0, -1).join(", ")} → ${group.at(-1)}. The highlighted pins belong to this gate.`)
    : `${chip.pins[selectedChipPin - 1]} supplies ${chip.pins[selectedChipPin - 1] === "VCC" ? "power" : "ground"} to the chip.`;
  document.getElementById("gate-title").textContent = device === "7483" ? "Try the four-bit adder" : `Try the ${chip.gate} gate`;
  const adder = device === "7483";
  document.getElementById("gate-a").textContent = `A: ${adder ? chipA.toString(2).padStart(4, "0") : chipA}`;
  document.getElementById("gate-b").textContent = `B: ${adder ? chipB.toString(2).padStart(4, "0") : chipB}`;
  document.getElementById("gate-b").hidden = chip.gate === "NOT";
  const value = adder ? (chipA + chipB).toString(2).padStart(5, "0") : gateResult(chip.gate, chipA, chipB);
  document.getElementById("gate-output").textContent = `${adder ? "C4 Σ" : "Y"}: ${value}`;
  document.getElementById("gate-head").innerHTML = adder ? "<th>A</th><th>B</th><th>C4 Σ4Σ3Σ2Σ1</th>"
    : chip.gate === "NOT" ? "<th>A</th><th>Y</th>" : "<th>A</th><th>B</th><th>Y</th>";
  const pairs = adder ? [[0, 0], [3, 5], [7, 9], [15, 15]]
    : chip.gate === "NOT" ? [[0, 0], [1, 0]] : [[0, 0], [0, 1], [1, 0], [1, 1]];
  document.getElementById("gate-truth").innerHTML = pairs.map(([a, b]) => {
    const result = adder ? (a + b).toString(2).padStart(5, "0") : gateResult(chip.gate, a, b);
    const active = a === chipA && (chip.gate === "NOT" || b === chipB) ? " class=\"active-row\"" : "";
    return `<tr${active}><td>${adder ? a.toString(2).padStart(4, "0") : a}</td>`
      + (chip.gate === "NOT" ? "" : `<td>${adder ? b.toString(2).padStart(4, "0") : b}</td>`)
      + `<td>${result}</td></tr>`;
  }).join("");
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("chip-device").addEventListener("change", () => {
    selectedChipPin = 1;
    chipA = 0;
    chipB = 0;
    updateChip();
  });
  for (const [id, key] of [["gate-a", "a"], ["gate-b", "b"]]) {
    document.getElementById(id).addEventListener("click", () => {
      const limit = document.getElementById("chip-device").value === "7483" ? 16 : 2;
      if (key === "a") chipA = (chipA + 1) % limit;
      else chipB = (chipB + 1) % limit;
      updateChip();
    });
  }
  updateChip();
  ["cv", "cb"].forEach(id => document.getElementById(id).addEventListener("input", convertNumber));
  ["a1", "a2", "ao", "ab"].forEach(id => document.getElementById(id).addEventListener("input", calculate));

  const tabs = [...document.querySelectorAll("[data-tab]")];
  tabs.forEach((button, index) => {
    button.addEventListener("click", () => activateTab(button));
    button.addEventListener("keydown", event => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      let next = index;
      if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
      if (event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = tabs.length - 1;
      tabs[next].focus();
      activateTab(tabs[next]);
    });
  });
});
