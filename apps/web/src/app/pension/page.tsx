import PageHeader from "@/components/PageHeader";
import LivePension from "@/components/pension/LivePension";

export const metadata = { title: "My pension · Accnomos", robots: { index: false, follow: false } };

export default function PensionPage() {
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        title="My pension"
        description="Your own pensions in one place: what each is worth, what goes in, and how much of your yearly allowance is left. Records only, not advice."
      />
      <LivePension />
    </div>
  );
}
