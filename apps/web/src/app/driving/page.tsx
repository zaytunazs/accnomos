import PageHeader from "@/components/PageHeader";
import LiveDriving from "@/components/driving/LiveDriving";

export const metadata = { title: "Driving · Accnomos", robots: { index: false, follow: false } };

export default function DrivingPage() {
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        title="Driving"
        description="For private hire drivers: what each platform paid and kept, your business miles, and when your licences run out. Every figure is added up by code."
      />
      <LiveDriving />
    </div>
  );
}
