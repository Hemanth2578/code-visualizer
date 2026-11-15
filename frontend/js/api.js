// Client for the backend API.

export async function getAlgorithms() {
  const response = await fetch("/api/algorithms");
  if (!response.ok) {
    throw new Error(`The server returned ${response.status}.`);
  }
  return response.json();
}

export async function runCode(code) {
  const response = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
  if (!response.ok) {
    throw new Error(`The server returned ${response.status}.`);
  }
  return response.json();
}
