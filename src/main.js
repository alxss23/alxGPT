const OPCODES = {
  LOAD: 0x10,
  ADD: 0x20,
  SUB: 0x30,
  STORE: 0x40,
  OUT: 0x50,
  HALT: 0xff,
};

const ADDRESSES = {
  var1: 0x10,
  var2: 0x11,
  result: 0x12,
};

const state = createInitialState();

const elements = {
  pythonCode: document.querySelector("#python-code"),
  varA: document.querySelector("#var-a"),
  varB: document.querySelector("#var-b"),
  compileButton: document.querySelector("#compile-button"),
  stepButton: document.querySelector("#step-button"),
  runButton: document.querySelector("#run-button"),
  resetButton: document.querySelector("#reset-button"),
  soundButton: document.querySelector("#sound-button"),
  hexModeButton: document.querySelector("#hex-mode-button"),
  binModeButton: document.querySelector("#bin-mode-button"),
  errorMessage: document.querySelector("#error-message"),
  compileStatus: document.querySelector("#compile-status"),
  phaseBadge: document.querySelector("#phase-badge"),
  machineCodeLabel: document.querySelector("#machine-code-label"),
  pythonPreview: document.querySelector("#python-preview"),
  parsedPreview: document.querySelector("#parsed-preview"),
  assemblyPreview: document.querySelector("#assembly-preview"),
  hexPreview: document.querySelector("#hex-preview"),
  instructionCounter: document.querySelector("#instruction-counter"),
  memory: document.querySelector("#memory"),
  sequence: document.querySelector("#sequence"),
  sequenceStatus: document.querySelector("#sequence-status"),
  timeline: document.querySelector("#timeline"),
  registers: {
    pc: document.querySelector("#reg-pc"),
    mar: document.querySelector("#reg-mar"),
    mdr: document.querySelector("#reg-mdr"),
    ir: document.querySelector("#reg-ir"),
    acc: document.querySelector("#reg-acc"),
    out: document.querySelector("#reg-out"),
  },
  signals: {
    addressBus: document.querySelector("#address-bus"),
    dataBus: document.querySelector("#data-bus"),
    controlUnit: document.querySelector("#control-unit"),
    aluState: document.querySelector("#alu-state"),
  },
};

let autoRunHandle = null;
let audioContext = null;

function createInitialState() {
  return {
    compiled: null,
    memory: [],
    logs: [
      "Digite uma expressão em Python, compile e acompanhe o caminho até o hexadecimal e a execução na CPU.",
    ],
    registers: {
      pc: 0,
      mar: null,
      mdr: null,
      ir: null,
      acc: 0,
      out: null,
    },
    decodedInstruction: null,
    phase: "idle",
    halted: true,
    executionCount: 0,
    soundEnabled: true,
    machineFormat: "hex",
  };
}

function compileProgram() {
  const code = elements.pythonCode.value.trim();
  const firstValue = Number(elements.varA.value);
  const secondValue = Number(elements.varB.value);
  const parsed = parsePythonLikeExpression(code);

  if (!parsed.valid) {
    showError(parsed.error);
    return;
  }

  if (!Number.isFinite(firstValue) || !Number.isFinite(secondValue)) {
    showError("Informe números válidos para as duas variáveis.");
    return;
  }

  const compiled = buildCompiledProgram(parsed, firstValue, secondValue);
  hydrateStateFromCompiled(compiled);
  hideError();
  playTone(660, 0.08, "triangle");
  render();
}

function parsePythonLikeExpression(code) {
  const pattern =
    /^([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\s*([+-])\s*([A-Za-z_]\w*)$/;
  const match = code.match(pattern);

  if (!match) {
    return {
      valid: false,
      error: "Use o formato resultado = a + b ou saida = x - y, com apenas duas variáveis.",
    };
  }

  const [, target, left, operator, right] = match;

  if (left === right) {
    return {
      valid: false,
      error: "Use duas variáveis distintas para manter a simulação didática.",
    };
  }

  return {
    valid: true,
    target,
    left,
    right,
    operator,
  };
}

function buildCompiledProgram(parsed, firstValue, secondValue) {
  const opName = parsed.operator === "+" ? "ADD" : "SUB";
  const humanOperation = parsed.operator === "+" ? "Somar" : "Subtrair";
  const expectedResult =
    parsed.operator === "+" ? firstValue + secondValue : firstValue - secondValue;

  const instructions = [
    createInstruction(0x00, "LOAD", ADDRESSES.var1, `Carrega ${parsed.left} no acumulador.`),
    createInstruction(0x01, opName, ADDRESSES.var2, `${humanOperation} o valor de ${parsed.right}.`),
    createInstruction(0x02, "STORE", ADDRESSES.result, `Guarda o resultado em ${parsed.target}.`),
    createInstruction(0x03, "OUT", ADDRESSES.result, "Envia o resultado para a saída."),
    createInstruction(0x04, "HALT", null, "Encerra a execução."),
  ];

  const data = [
    createData(ADDRESSES.var1, parsed.left, firstValue, `Valor inicial da variável ${parsed.left}.`),
    createData(ADDRESSES.var2, parsed.right, secondValue, `Valor inicial da variável ${parsed.right}.`),
    createData(ADDRESSES.result, parsed.target, 0, `Espaço reservado para ${parsed.target}.`),
  ];

  return {
    source: `${parsed.target} = ${parsed.left} ${parsed.operator} ${parsed.right}`,
    parsedSummary: `${humanOperation} ${parsed.left} com ${parsed.right} e guardar em ${parsed.target}`,
    assembly: instructions.map((item) => item.label),
    machineCode: instructions.map((item) => item.hex),
    expectedResult,
    instructions,
    data,
  };
}

function createInstruction(address, opcode, operand, description) {
  const label = operand === null ? opcode : `${opcode} ${toHexByte(operand)}`;
  const hex = toInstructionHex(opcode, operand ?? 0x00);
  const bin = toInstructionBinary(opcode, operand ?? 0x00);

  return {
    address,
    type: "instruction",
    label,
    opcode,
    operand,
    hex,
    bin,
    description,
  };
}

function createData(address, label, value, description) {
  return {
    address,
    type: "data",
    label,
    value,
    hex: toHexByte(value),
    bin: toBinaryByte(value),
    description,
  };
}

function hydrateStateFromCompiled(compiled) {
  stopAutoRun();
  state.compiled = compiled;
  state.memory = [...compiled.instructions, ...compiled.data];
  state.logs = [
    `Compilação concluída: a expressão em Python virou ${compiled.instructions.length} instruções.`,
    `Código de máquina inicial: ${compiled.instructions.map((instruction) => getInstructionCode(instruction)).join("  ")}.`,
    "Pressione Avançar ciclo para acompanhar busca, decodificação e execução.",
  ];
  state.registers = {
    pc: 0,
    mar: null,
    mdr: null,
    ir: null,
    acc: 0,
    out: null,
  };
  state.decodedInstruction = null;
  state.phase = "idle";
  state.halted = false;
  state.executionCount = 0;
}

function render() {
  renderPipeline();
  renderRegisters();
  renderSignals();
  renderMemory();
  renderSequence();
  renderTimeline();

  elements.instructionCounter.textContent = `Instruções executadas: ${state.executionCount}`;
  elements.phaseBadge.textContent = getPhaseLabel();
  elements.compileStatus.textContent = state.compiled
    ? "Programa compilado"
    : "Aguardando compilação";
  elements.runButton.textContent = autoRunHandle === null ? "Executar tudo" : "Pausar execução";
  elements.soundButton.textContent = state.soundEnabled ? "Som ligado" : "Som desligado";
  elements.stepButton.disabled = !state.compiled || state.halted;
  elements.runButton.disabled = !state.compiled || state.halted;
  elements.sequenceStatus.textContent = getSequenceStatus();
  elements.hexModeButton.classList.toggle("button--active", state.machineFormat === "hex");
  elements.binModeButton.classList.toggle("button--active", state.machineFormat === "bin");
  elements.machineCodeLabel.textContent =
    state.machineFormat === "bin" ? "Código de máquina em binário" : "Código de máquina em hexadecimal";
}

function renderPipeline() {
  if (!state.compiled) {
    elements.pythonPreview.textContent = elements.pythonCode.value.trim() || "resultado = a + b";
    elements.parsedPreview.textContent = "Aguardando compilação";
    elements.assemblyPreview.textContent = "LOAD 0x10\nADD 0x11\nSTORE 0x12\nOUT 0x12\nHALT";
    elements.hexPreview.textContent = getDefaultMachineCodePreview();
    return;
  }

  elements.pythonPreview.textContent = state.compiled.source;
  elements.parsedPreview.textContent = state.compiled.parsedSummary;
  elements.assemblyPreview.textContent = state.compiled.assembly
    .map((line, index) => `${index.toString().padStart(2, "0")}: ${line}`)
    .join("\n");
  elements.hexPreview.textContent = state.compiled.instructions
    .map((instruction, index) => `${index.toString().padStart(2, "0")}: ${getInstructionCode(instruction)}`)
    .join("\n");
}

function renderRegisters() {
  elements.registers.pc.textContent = String(state.registers.pc);
  elements.registers.mar.textContent = formatValue(state.registers.mar);
  elements.registers.mdr.textContent = formatValue(state.registers.mdr);
  elements.registers.ir.textContent = state.registers.ir ? state.registers.ir.label : "-";
  elements.registers.acc.textContent = String(state.registers.acc);
  elements.registers.out.textContent = formatValue(state.registers.out);
}

function renderSignals() {
  elements.signals.addressBus.textContent =
    state.registers.mar === null ? "Aguardando" : formatAddress(state.registers.mar);
  elements.signals.dataBus.textContent =
    state.registers.mdr === null ? "Aguardando" : formatValue(state.registers.mdr);
  elements.signals.controlUnit.textContent = getControlText();
  elements.signals.aluState.textContent = getAluText();
}

function renderMemory() {
  elements.memory.innerHTML = "";

  if (state.memory.length === 0) {
    const placeholder = document.createElement("p");
    placeholder.textContent = "Compile um programa para montar a memória compartilhada.";
    elements.memory.append(placeholder);
    return;
  }

  state.memory
    .slice()
    .sort((left, right) => left.address - right.address)
    .forEach((cell) => {
      const card = document.createElement("article");
      card.className = "memory-cell";

      if (state.registers.pc === cell.address && !state.halted) {
        card.classList.add("memory-cell--pc");
      }

      if (state.registers.mar === cell.address) {
        card.classList.add("memory-cell--mar");
      }

      if (state.registers.ir?.address === cell.address) {
        card.classList.add("memory-cell--ir");
      }

      card.innerHTML = `
        <div class="memory-cell__address">Endereço ${formatAddress(cell.address)}</div>
        <span class="memory-cell__meta">${cell.type === "instruction" ? "Instrução" : "Dado"}</span>
        <div class="memory-cell__content">${getCellContent(cell)}</div>
        <div class="memory-cell__hex">${getCellMachineValue(cell)}</div>
        <p class="memory-cell__hint">${cell.description}</p>
      `;

      elements.memory.append(card);
    });
}

function renderTimeline() {
  elements.timeline.innerHTML = "";

  state.logs.forEach((entry) => {
    const item = document.createElement("li");
    item.textContent = entry;
    elements.timeline.append(item);
  });
}

function renderSequence() {
  elements.sequence.innerHTML = "";

  if (!state.compiled) {
    const placeholder = document.createElement("p");
    placeholder.textContent = "Compile um programa para ver a ordem de execução das instruções.";
    elements.sequence.append(placeholder);
    return;
  }

  state.compiled.instructions.forEach((instruction, index) => {
    const card = document.createElement("article");
    const status = getInstructionSequenceStatus(index, instruction);
    card.className = `sequence-card sequence-card--${status}`;

    card.innerHTML = `
      <span class="sequence-card__step">Passo ${index + 1}</span>
      <h3 class="sequence-card__title">${instruction.label}</h3>
      <p class="sequence-card__meta">${getInstructionCode(instruction)}</p>
      <p class="sequence-card__status">${getInstructionStatusLabel(status, index)}</p>
    `;

    elements.sequence.append(card);
  });
}

function advanceCycle() {
  if (!state.compiled || state.halted) {
    stopAutoRun();
    return;
  }

  switch (state.phase) {
    case "idle":
      state.phase = "fetch-address";
      state.registers.mar = state.registers.pc;
      state.registers.mdr = null;
      pushLog(`Busca: a unidade de controle copiou o PC ${formatAddress(state.registers.pc)} para o MAR.`);
      playTone(420, 0.07, "sine");
      break;
    case "fetch-address": {
      state.phase = "fetch-read";
      const instruction = getMemoryCell(state.registers.mar);
      state.registers.mdr = instruction ? getInstructionCode(instruction) : null;
      pushLog(`Busca: a memória respondeu com o código de máquina ${state.registers.mdr}.`);
      playTone(520, 0.07, "triangle");
      break;
    }
    case "fetch-read": {
      state.phase = "decode";
      const instruction = getMemoryCell(state.registers.mar);
      state.registers.ir = instruction;
      state.decodedInstruction = instruction;
      state.registers.pc += 1;
      pushLog(`Decodificação: o IR recebeu ${instruction.label}, vindo do código ${getInstructionCode(instruction)}.`);
      playTone(620, 0.08, "square");
      break;
    }
    case "decode":
      state.phase = "execute";
      pushLog(`Preparação: a CPU identificou o opcode ${state.decodedInstruction.opcode}.`);
      playTone(680, 0.06, "triangle");
      break;
    case "execute":
      executeInstruction();
      break;
    default:
      state.phase = "idle";
  }

  render();
}

function executeInstruction() {
  const instruction = state.decodedInstruction;
  if (!instruction) {
    state.phase = "idle";
    return;
  }

  const { opcode, operand } = instruction;

  if (opcode === "LOAD") {
    const value = readData(operand);
    state.registers.mar = operand;
    state.registers.mdr = value;
    state.registers.acc = value ?? 0;
    pushLog(`Execução: LOAD moveu ${value} para o acumulador.`);
    playTone(720, 0.09, "sine");
  } else if (opcode === "ADD") {
    const value = readData(operand) ?? 0;
    const previous = state.registers.acc;
    state.registers.mar = operand;
    state.registers.mdr = value;
    state.registers.acc = previous + value;
    pushLog(`Execução: a ULA somou ${previous} + ${value} = ${state.registers.acc}.`);
    playTone(840, 0.11, "triangle");
  } else if (opcode === "SUB") {
    const value = readData(operand) ?? 0;
    const previous = state.registers.acc;
    state.registers.mar = operand;
    state.registers.mdr = value;
    state.registers.acc = previous - value;
    pushLog(`Execução: a ULA subtraiu ${previous} - ${value} = ${state.registers.acc}.`);
    playTone(360, 0.12, "sawtooth");
  } else if (opcode === "STORE") {
    state.registers.mar = operand;
    state.registers.mdr = state.registers.acc;
    writeData(operand, state.registers.acc);
    pushLog(`Execução: STORE gravou ${state.registers.acc} na memória em ${formatAddress(operand)}.`);
    playTone(580, 0.08, "square");
  } else if (opcode === "OUT") {
    const value = readData(operand);
    state.registers.mar = operand;
    state.registers.mdr = value;
    state.registers.out = value;
    pushLog(`Execução: OUT enviou ${value} para a saída do sistema.`);
    playTone(960, 0.16, "triangle");
  } else if (opcode === "HALT") {
    state.halted = true;
    state.registers.mar = null;
    state.registers.mdr = null;
    pushLog(`Execução: HALT encerrou o programa. Saída final = ${state.registers.out}.`);
    playTone(1080, 0.2, "sine");
  }

  state.executionCount += 1;
  state.decodedInstruction = null;

  if (!state.halted) {
    state.phase = "idle";
  } else {
    stopAutoRun();
    state.phase = "halted";
  }
}

function resetSimulation() {
  stopAutoRun();
  const preservedSound = state.soundEnabled;
  Object.assign(state, createInitialState());
  state.soundEnabled = preservedSound;
  hideError();
  render();
}

function toggleAutoRun() {
  if (!state.compiled || state.halted) {
    return;
  }

  if (autoRunHandle !== null) {
    stopAutoRun();
    render();
    return;
  }

  autoRunHandle = window.setInterval(() => {
    advanceCycle();
    if (state.halted) {
      stopAutoRun();
      render();
    }
  }, 950);

  render();
}

function toggleSound() {
  state.soundEnabled = !state.soundEnabled;
  render();
}

function stopAutoRun() {
  if (autoRunHandle !== null) {
    window.clearInterval(autoRunHandle);
    autoRunHandle = null;
  }
}

function getMemoryCell(address) {
  return state.memory.find((cell) => cell.address === address) ?? null;
}

function readData(address) {
  const cell = getMemoryCell(address);
  return cell && cell.type === "data" ? cell.value : null;
}

function writeData(address, value) {
  const cell = getMemoryCell(address);
  if (!cell || cell.type !== "data") {
    return;
  }

  cell.value = value;
  cell.hex = toHexByte(value);
  cell.bin = toBinaryByte(value);
}

function getCellContent(cell) {
  return cell.type === "instruction" ? cell.label : `${cell.label} = ${cell.value}`;
}

function getInstructionSequenceStatus(index, instruction) {
  if (!state.compiled) {
    return "pending";
  }

  if (state.executionCount > index) {
    return "done";
  }

  if (state.registers.ir?.address === instruction.address) {
    return "active";
  }

  if (state.registers.pc === instruction.address && !state.halted) {
    return "active";
  }

  return "pending";
}

function getInstructionStatusLabel(status, index) {
  if (status === "done") {
    return "Concluída";
  }

  if (status === "active") {
    if (state.phase === "fetch-address" || state.phase === "fetch-read") {
      return "Sendo buscada na memória";
    }

    if (state.phase === "decode") {
      return "Sendo decodificada";
    }

    if (state.phase === "execute") {
      return "Sendo executada agora";
    }

    return "Próxima da fila";
  }

  return `Aguardando execução na posição ${index + 1}`;
}

function getPhaseLabel() {
  if (!state.compiled) {
    return "Pronto";
  }

  if (state.phase === "halted") {
    return "HALT";
  }

  const labels = {
    idle: "Aguardando",
    "fetch-address": "Busca 1/2",
    "fetch-read": "Busca 2/2",
    decode: "Decodificação",
    execute: "Execução",
  };

  return labels[state.phase] ?? "Pronto";
}

function getSequenceStatus() {
  if (!state.compiled) {
    return "Aguardando compilação";
  }

  if (state.phase === "halted") {
    return "Sequência concluída";
  }

  if (state.registers.ir) {
    return `Executando ${state.registers.ir.label}`;
  }

  const nextInstruction = state.compiled.instructions[state.registers.pc];
  if (nextInstruction) {
    return `Próxima: ${nextInstruction.label}`;
  }

  return "Sequência pronta";
}

function getInstructionCode(instruction) {
  return state.machineFormat === "bin" ? instruction.bin : instruction.hex;
}

function getCellMachineValue(cell) {
  return state.machineFormat === "bin" ? cell.bin : cell.hex;
}

function formatAddress(address) {
  return state.machineFormat === "bin" ? toBinaryByte(address) : toHexByte(address);
}

function getDefaultMachineCodePreview() {
  if (state.machineFormat === "bin") {
    return "0b0001000000010000\n0b0010000000010001\n0b0100000000010010\n0b0101000000010010\n0b1111111100000000";
  }

  return "0x1010\n0x2011\n0x4012\n0x5012\n0xFF00";
}

function getControlText() {
  if (!state.compiled) {
    return "Compile um programa";
  }

  if (state.phase === "halted") {
    return "Programa encerrado";
  }

  switch (state.phase) {
    case "fetch-address":
      return "PC -> MAR";
    case "fetch-read":
      return "Memória -> MDR";
    case "decode":
      return "IR interpretando opcode";
    case "execute":
      return state.registers.ir ? `Executando ${state.registers.ir.opcode}` : "Executando";
    default:
      return "Pronta";
  }
}

function getAluText() {
  if (!state.compiled || state.phase !== "execute" || !state.registers.ir) {
    return "Sem operação";
  }

  if (state.registers.ir.opcode === "ADD") {
    return "Somando operandos";
  }

  if (state.registers.ir.opcode === "SUB") {
    return "Subtraindo operandos";
  }

  if (state.registers.ir.opcode === "LOAD") {
    return "Carregando para ACC";
  }

  if (state.registers.ir.opcode === "STORE") {
    return "Gravando na memória";
  }

  if (state.registers.ir.opcode === "OUT") {
    return "Enviando para saída";
  }

  if (state.registers.ir.opcode === "HALT") {
    return "Finalizando";
  }

  return "Sem operação";
}

function toInstructionHex(opcode, operand) {
  return `0x${OPCODES[opcode].toString(16).toUpperCase().padStart(2, "0")}${operand
    .toString(16)
    .toUpperCase()
    .padStart(2, "0")}`;
}

function toHexByte(value) {
  const normalized = ((value % 256) + 256) % 256;
  return `0x${normalized.toString(16).toUpperCase().padStart(2, "0")}`;
}

function toInstructionBinary(opcode, operand) {
  return `0b${OPCODES[opcode].toString(2).padStart(8, "0")}${operand
    .toString(2)
    .padStart(8, "0")}`;
}

function toBinaryByte(value) {
  const normalized = ((value % 256) + 256) % 256;
  return `0b${normalized.toString(2).padStart(8, "0")}`;
}

function formatValue(value) {
  if (value === null || value === undefined) {
    return "-";
  }

  if (typeof value === "number") {
    return String(value);
  }

  return String(value);
}

function pushLog(message) {
  state.logs = [message, ...state.logs].slice(0, 12);
}

function showError(message) {
  elements.errorMessage.hidden = false;
  elements.errorMessage.textContent = message;
  playTone(220, 0.14, "sawtooth");
}

function hideError() {
  elements.errorMessage.hidden = true;
  elements.errorMessage.textContent = "";
}

function playTone(frequency, duration, type) {
  if (!state.soundEnabled) {
    return;
  }

  const AudioCtor = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtor) {
    return;
  }

  if (!audioContext) {
    audioContext = new AudioCtor();
  }

  if (audioContext.state === "suspended") {
    audioContext.resume().catch(() => {});
  }

  const oscillator = audioContext.createOscillator();
  const gainNode = audioContext.createGain();
  const now = audioContext.currentTime;

  oscillator.type = type;
  oscillator.frequency.setValueAtTime(frequency, now);
  gainNode.gain.setValueAtTime(0.0001, now);
  gainNode.gain.exponentialRampToValueAtTime(0.08, now + 0.01);
  gainNode.gain.exponentialRampToValueAtTime(0.0001, now + duration);
  oscillator.connect(gainNode);
  gainNode.connect(audioContext.destination);
  oscillator.start(now);
  oscillator.stop(now + duration + 0.02);
}

function setMachineFormat(format) {
  state.machineFormat = format;
  render();
}

elements.compileButton.addEventListener("click", compileProgram);
elements.stepButton.addEventListener("click", advanceCycle);
elements.runButton.addEventListener("click", toggleAutoRun);
elements.resetButton.addEventListener("click", resetSimulation);
elements.soundButton.addEventListener("click", toggleSound);
elements.hexModeButton.addEventListener("click", () => setMachineFormat("hex"));
elements.binModeButton.addEventListener("click", () => setMachineFormat("bin"));

render();
