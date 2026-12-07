import { BentoFeatures } from "@/components/landing/bento-features";
import { FooterCta } from "@/components/landing/footer-cta";
import { HorizontalScroll } from "@/components/landing/horizontal-scroll";
import { LandingNav } from "@/components/landing/landing-nav";
import { PinnedHero } from "@/components/landing/pinned-hero";
import { SocialProof } from "@/components/landing/social-proof";

export default function HomePage() {
  return (
    <>
      <LandingNav />
      <main className="bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-50)]">
        <PinnedHero />
        <BentoFeatures />
        <HorizontalScroll />
        <SocialProof />
        <FooterCta />
      </main>
    </>
  );
}