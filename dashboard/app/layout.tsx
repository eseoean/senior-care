import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

const title = "안심결 | 독거노인 생활안전 모니터링";
const description =
  "가상 생활 신호와 개인별 생활 패턴을 역할·담당 범위에 따라 안전하게 관리하는 독거노인 생활안전 대시보드";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host =
    requestHeaders.get("x-forwarded-host") ??
    requestHeaders.get("host") ??
    "localhost:3000";
  const protocol =
    requestHeaders.get("x-forwarded-proto") ??
    (host.startsWith("localhost") ? "http" : "https");
  const imageUrl = `${protocol}://${host}/og-access.png`;

  return {
    title,
    description,
    openGraph: {
      title,
      description,
      type: "website",
      locale: "ko_KR",
      images: [{ url: imageUrl, width: 1717, height: 916, alt: "안심결 역할별 생활안전 정보 접근" }],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [imageUrl],
    },
  };
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
