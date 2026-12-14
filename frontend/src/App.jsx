import { Navigate, Route, Routes } from "react-router-dom";
import {
  CompanyProfilePage,
  DirectoryPage,
  IndividualProfilePage,
  LoginPage,
  NotFoundPage,
  RegisterPage,
} from "./pages.jsx";

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/dashboard" element={<DirectoryPage />} />
      <Route path="/individuals/:id" element={<IndividualProfilePage />} />
      <Route path="/companies/:id" element={<CompanyProfilePage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export default App;
