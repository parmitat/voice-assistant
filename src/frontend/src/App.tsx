import { Routes, Route } from "react-router-dom";
import AppShell from "@/components/layout/AppShell";
import Overview from "@/pages/Overview";
import CallExplorer from "@/pages/CallExplorer";
import CallDetail from "@/pages/CallDetail";
import Policies from "@/pages/Policies";
import InvariantLab from "@/pages/InvariantLab";
import MutationLab from "@/pages/MutationLab";
import PerformanceLab from "@/pages/PerformanceLab";
import NotFound from "@/pages/NotFound";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Overview />} />
        <Route path="/calls" element={<CallExplorer />} />
        <Route path="/calls/:callId" element={<CallDetail />} />
        <Route path="/policies" element={<Policies />} />
        <Route path="/invariants" element={<InvariantLab />} />
        <Route path="/mutation-lab" element={<MutationLab />} />
        <Route path="/performance-lab" element={<PerformanceLab />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
