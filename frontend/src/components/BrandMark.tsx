import Image from "next/image";

type BrandMarkProps = {
  className?: string;
  variant?: "light" | "dark";
};

/** Decorative vector mark; the nearby brand text supplies the accessible name. */
export function BrandMark({ className = "", variant = "light" }: BrandMarkProps) {
  return (
    <Image
      src={variant === "dark" ? "/brand/rayachoti-rentals-mark-inverse.svg" : "/brand/rayachoti-rentals-mark.svg"}
      alt=""
      width={48}
      height={48}
      unoptimized
      className={`shrink-0 object-contain ${className}`}
    />
  );
}
