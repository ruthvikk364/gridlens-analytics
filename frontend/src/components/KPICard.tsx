interface KPICardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  color?: "indigo" | "green" | "amber" | "red" | "slate";
  icon?: React.ReactNode;
}

const colorMap = {
  indigo: "bg-indigo-50 border-indigo-200 text-indigo-700",
  green: "bg-green-50 border-green-200 text-green-700",
  amber: "bg-amber-50 border-amber-200 text-amber-700",
  red: "bg-red-50 border-red-200 text-red-700",
  slate: "bg-slate-50 border-slate-200 text-slate-700",
};

const valueColorMap = {
  indigo: "text-indigo-900",
  green: "text-green-900",
  amber: "text-amber-900",
  red: "text-red-900",
  slate: "text-slate-900",
};

export default function KPICard({
  title,
  value,
  subtitle,
  color = "slate",
  icon,
}: KPICardProps) {
  return (
    <div
      className={`rounded-xl border p-5 ${colorMap[color]} flex flex-col gap-2`}
    >
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium opacity-80">{title}</p>
        {icon && <span className="opacity-60">{icon}</span>}
      </div>
      <p className={`text-3xl font-bold ${valueColorMap[color]}`}>{value}</p>
      {subtitle && <p className="text-xs opacity-60">{subtitle}</p>}
    </div>
  );
}
