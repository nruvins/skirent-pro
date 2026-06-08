export interface ClientIdentity {
  id: number;
  first_name: string;
  last_name: string;
}

export function hasCyrillic(text: string) {
  return /[\u0400-\u04FF]/.test(text);
}

export function isDemoClient(client: Pick<ClientIdentity, "first_name" | "last_name">) {
  const fullName = `${client.first_name} ${client.last_name}`.trim().toLowerCase();
  if (hasCyrillic(fullName)) {
    return false;
  }
  return fullName.includes("demo") || fullName.includes("client") || fullName === "test user";
}

export function nonDemoClientIds(clients: ClientIdentity[]) {
  return new Set(clients.filter((client) => !isDemoClient(client)).map((client) => client.id));
}

