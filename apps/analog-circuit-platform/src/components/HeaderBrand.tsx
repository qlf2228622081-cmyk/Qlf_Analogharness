type HeaderBrandProps = {
  logoSrc: string;
  primaryName: string;
  subtitle: string;
};

export function HeaderBrand({ logoSrc, primaryName, subtitle }: HeaderBrandProps) {
  return (
    <div className="flex items-center gap-2 text-left sm:gap-3">
      <img src={logoSrc} alt={primaryName} className="size-10 shrink-0 rounded-lg object-cover sm:size-12" />
      <div className="flex flex-col">
        <span className="whitespace-nowrap font-display text-base font-semibold leading-tight tracking-tight text-slate-950 sm:text-lg">
          {primaryName}
        </span>
        <span className="mt-0.5 hidden text-xs leading-tight text-slate-500 sm:block">{subtitle}</span>
      </div>
    </div>
  );
}
