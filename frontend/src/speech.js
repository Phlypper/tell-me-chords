export function canSpeak() {
  return "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
}

export function speak(text, { rate = 1, pitch = 1, volume = 1 } = {}) {
  if (!canSpeak()) return;

  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.rate = rate;
  u.pitch = pitch;
  u.volume = volume;
  window.speechSynthesis.speak(u);
}

export function stopSpeaking() {
  if (!canSpeak()) return;
  window.speechSynthesis.cancel();
}

export function formatVoicingForSpeech(voicing) {
  // voicing.frets is 6 strings low->high: E A D G B e
  const stringNames = ["Low E", "A", "D", "G", "B", "High e"];
  const parts = [];

  for (let i = 0; i < 6; i++) {
    const f = voicing.frets[i];
    if (f === null || f === undefined) {
      parts.push(`${stringNames[i]} muted`);
    } else if (f === 0) {
      parts.push(`${stringNames[i]} open`);
    } else {
      parts.push(`${stringNames[i]} fret ${f}`);
    }
  }

  return `${voicing.name}. ${parts.join(", ")}.`;
}
