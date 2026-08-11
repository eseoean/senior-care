import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

const title = "안심결 | 독거노인 생활안전 모니터링";
const description =
  "가상 생활 신호를 자동 평가하고 미응답 시 보호자·사회복지사·관리자에게 순차 연결하는 독거노인 생활안전 대시보드";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host =
    requestHeaders.get("x-forwarded-host") ??
    requestHeaders.get("host") ??
    "localhost:3000";
  const protocol =
    requestHeaders.get("x-forwarded-proto") ??
    (host.startsWith("localhost") ? "http" : "https");
  const imageUrl = `${protocol}://${host}/og-escalation.png`;

  return {
    title,
    description,
    openGraph: {
      title,
      description,
      type: "website",
      locale: "ko_KR",
      images: [{ url: imageUrl, width: 1731, height: 909, alt: "안심결 보호자·사회복지사·관리자 순차 연락" }],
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
