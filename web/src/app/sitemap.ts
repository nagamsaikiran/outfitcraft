import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["/", "/demo", "/privacy"].map((path) => ({
    url: new URL(path, SITE_URL).href,
  }));
}
