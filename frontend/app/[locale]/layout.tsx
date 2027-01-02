import type { Metadata, Viewport } from "next";
import { Inter, Source_Serif_4, Space_Grotesk } from "next/font/google";
import { notFound } from "next/navigation";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { routing } from "@/lib/i18n/routing";
import { THEME_SCRIPT } from "@/lib/theme";
import { QueryProvider } from "@/providers/query-provider";
import "../globals.css";

// Next.js downloads the fonts when it builds and serves them itself.
const inter = Inter({ subsets: ["latin", "latin-ext"], variable: "--font-inter" });
const spaceGrotesk = Space_Grotesk({
  subsets: ["latin", "latin-ext"],
  variable: "--font-space-grotesk",
});
// Only for the words of an offer. Without `preload`, the file is downloaded when there are
// words to draw with it, and not with the page.
const sourceSerif = Source_Serif_4({
  subsets: ["latin", "latin-ext"],
  variable: "--font-source-serif",
  preload: false,
});

// Without "cover", the safe area insets of the phone are always 0.
export const viewport: Viewport = { viewportFit: "cover" };

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: LayoutProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }
  const t = await getTranslations({ locale, namespace: "Metadata" });

  return { title: t("title"), description: t("description") };
}

export default async function LocaleLayout({ children, params }: LayoutProps<"/[locale]">) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }
  // Lets next-intl render the pages at build time.
  setRequestLocale(locale);

  return (
    // The script in the head adds the theme to <html> before React takes over.
    <html
      lang={locale}
      className={`${inter.variable} ${spaceGrotesk.variable} ${sourceSerif.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <head>
        <script
          // biome-ignore lint/security/noDangerouslySetInnerHtml: a fixed text of our own, no input
          dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }}
        />
      </head>
      <body className="flex min-h-full flex-col">
        <NextIntlClientProvider>
          <QueryProvider>{children}</QueryProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
