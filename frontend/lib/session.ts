// The token lives in memory only. A page reload clears it and sends the user to /login.
let token: string | null = null;

export function setToken(value: string | null): void {
  token = value;
}

export function getToken(): string | null {
  return token;
}
