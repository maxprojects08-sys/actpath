import Fallback from "@/components/Fallback";

export const metadata = { title: "Page not found. ActPath" };

export default function NotFound() {
  return <Fallback heading="There is no page here" body="The link may be old, or the address has a typo. The check itself always starts from the home page." />;
}
