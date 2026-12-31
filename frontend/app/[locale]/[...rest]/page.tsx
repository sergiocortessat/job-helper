import { notFound } from "next/navigation";

// Sends every unknown address to the translated 404 page.
export default function UnknownPage() {
  notFound();
}
