import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./hooks/useAuth";
import Layout from "./layouts/Layout";
import Login from "./applications/Login";
import Dashboard from "./applications/Dashboard";
import Catalog from "./applications/Catalog";
import CourseDetail from "./applications/CourseDetail";
import DegreeAudit from "./applications/DegreeAudit";
import AcademicPlanner from "./applications/AcademicPlanner";
import ClassPlanner from "./applications/ClassPlanner";
import AcademicCalendar from "./applications/AcademicCalendar";
import MyCourses from "./applications/MyCourses";
import CourseWorkspace from "./applications/CourseWorkspace";
import Lectures from "./applications/Lectures";
import Readings from "./applications/Readings";
import Laboratory from "./applications/Laboratory";
import Assignments from "./applications/Assignments";
import AssignmentDetail from "./applications/AssignmentDetail";
import Examinations from "./applications/Examinations";
import Submissions from "./applications/Submissions";
import Grades from "./applications/Grades";
import GradingReport from "./applications/GradingReport";
import Feedback from "./applications/Feedback";
import AIFaculty from "./applications/AIFaculty";
import Discussions from "./applications/Discussions";
import OfficeHours from "./applications/OfficeHours";
import Transcript from "./applications/Transcript";
import Analytics from "./applications/Analytics";
import Admin from "./applications/Admin";
import Settings from "./applications/Settings";
import { Loading } from "./components/ui";

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: 60 }}><Loading label="Opening the Independent MIT campus…" /></div>;
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Login />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/catalog" element={<Catalog />} />
        <Route path="/catalog/:id" element={<CourseDetail />} />
        <Route path="/degree-audit" element={<DegreeAudit />} />
        <Route path="/planner" element={<AcademicPlanner />} />
        <Route path="/class-planner" element={<ClassPlanner />} />
        <Route path="/calendar" element={<AcademicCalendar />} />
        <Route path="/courses" element={<MyCourses />} />
        <Route path="/courses/:id" element={<CourseWorkspace />} />
        <Route path="/lectures" element={<Lectures />} />
        <Route path="/readings" element={<Readings />} />
        <Route path="/laboratory" element={<Laboratory />} />
        <Route path="/assignments" element={<Assignments />} />
        <Route path="/assignments/:id" element={<AssignmentDetail />} />
        <Route path="/examinations" element={<Examinations />} />
        <Route path="/submissions" element={<Submissions />} />
        <Route path="/grades" element={<Grades />} />
        <Route path="/grades/:id" element={<GradingReport />} />
        <Route path="/feedback" element={<Feedback />} />
        <Route path="/ai-faculty" element={<AIFaculty />} />
        <Route path="/discussions" element={<Discussions />} />
        <Route path="/office-hours" element={<OfficeHours />} />
        <Route path="/transcript" element={<Transcript />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
