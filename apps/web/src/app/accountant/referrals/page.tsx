import Referrals from "@/components/accountant/Referrals";
import PageHeader from "@/components/PageHeader";

export const metadata = { title: "Your referrals · Accnomos", robots: { index: false, follow: false } };

export default function ReferralsPage() {
  return (
    <div className="flex flex-col">
      <PageHeader title="Your referrals" description="The code for your clients, who has used it, and the commission you have earned." />
      <Referrals />
    </div>
  );
}
