import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

const title = "안심결 | 독거노인 생활안전 모니터링";
const description =
  "가상 생활 신호와 개인별 생활 패턴을 바탕으로 독거노인의 안전 상태와 확인 업무를 관리하는 사회복지사 대시보드";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host =
    requestHeaders.get("x-forwarded-host") ??
    requestHeaders.get("host") ??
    "localhost:3000";
  const protocol =
    requestHeaders.get("x-forwarded-proto") ??
    (host.startsWith("localhost") ? "http" : "https");
  const imageUrl = `${protocol}://${host}/og-pattern.png`;

  return {
    title,
    description,
    openGraph: {
      title,
      description,
      type: "website",
      locale: "ko_KR",
      images: [{ url: imageUrl, width: 1660, height: 948, alt: "안심결 개인별 생활 패턴 기반 안전 확인" }],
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
