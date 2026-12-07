import { TrainModel } from "@/components/admin/train-model";

export const metadata = {
  title: "Admin · Train Model",
};

export default function AdminTrainPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Train Model</h1>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Fine-tune the Granite TinyTimeMixer on a chosen region. Live
          progress is streamed below; past runs stay in the history table.
        </p>
      </div>
      <TrainModel />
    </div>
  );
}
