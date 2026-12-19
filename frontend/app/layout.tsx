import type { Metadata } from "next";
import "./globals.css";
import Nav from "@/components/Nav";
import { ThemeProvider } from "@/components/ThemeProvider";

export const metadata: Metadata = {
  title: "FIP · Financial & Economic Intelligence Platform",
  description: "Personal financial and economic intelligence platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <body className="antialiased">
        <ThemeProvider>
          <div className="flex min-h-screen">
            <Nav />
            <main className="flex-1 min-w-0 px-6 py-5 max-w-[1500px]">{children}</main>
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
