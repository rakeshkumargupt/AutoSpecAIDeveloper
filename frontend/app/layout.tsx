import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ARAP - AI Repo Automation Platform",
  description: "Automate repository code changes with AI-powered planning",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-gray-950 text-white antialiased">{children}</body>
    </html>
  );
}
