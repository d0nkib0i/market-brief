import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "@fontsource-variable/libre-franklin/wght.css";
import { Offline } from "@/components/Offline";
import { Vault } from "@/components/Vault";
import "./globals.css";

const base = process.env.NEXT_PUBLIC_BASE_PATH;

export const metadata: Metadata = {
  title: "Market Brief",
  description: "A private daily brief.",
  robots: { index: false, follow: false }, // keeps it out of search results
  referrer: "no-referrer", // outlets don't see where a click came from
  icons: { icon: `${base}/icon-192.png`, apple: `${base}/apple-touch-icon.png` },
  appleWebApp: { capable: true, title: "Market Brief", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f3f5f7" },
    { media: "(prefers-color-scheme: dark)", color: "#0f161d" },
  ],
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-GB">
      <body>
        <div className="page">
          <nav className="site" aria-label="Site">
            <Link href="/" className="brand">
              Market Brief
            </Link>
            <span>
              <Link href="/archive/">Archive</Link>
              <Link href="/track-record/">Track record</Link>
              <Link href="/about/">About</Link>
            </span>
          </nav>
          <main>
            <Vault>{children}</Vault>
          </main>
          <footer>
            <p>
              Companies are listed because they are exposed to the news. They are not recommendations, and nothing here
              is financial advice.
            </p>
            <p>
              News data from <a href="https://www.gdeltproject.org/">the GDELT Project</a>.
            </p>
          </footer>
        </div>
        <Offline />
      </body>
    </html>
  );
}
