import Image from "next/image";
import { SITE_NAME } from "@/lib/site";

export function Logo() {
  return (
    <Image
      src="/logo.svg"
      alt={SITE_NAME}
      width={126}
      height={26}
      loading="eager"
      className="h-6.5 w-auto"
    />
  );
}
