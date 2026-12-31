import { client } from "./generated/client.gen";

// The browser calls the API directly. NEXT_PUBLIC_ values are fixed when the app is built.
client.setConfig({ baseUrl: process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000" });

export { client as apiClient };
