import { GeistSans } from "geist/font/sans";
import "./globals.css";

export const metadata = {
  title: "QuickBasket | Support Console",
  description: "Try QuickBasket's support chat, customer support and tickets with sample orders.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={GeistSans.variable}>
      <body>{children}</body>
    </html>
  );
}

