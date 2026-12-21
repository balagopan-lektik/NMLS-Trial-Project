import { Navigate, Route, Routes } from "react-router-dom";
import { CompanyProfilePage } from "./pages/CompanyProfilePage.jsx";
import { DirectoryPage } from "./pages/DirectoryPage.jsx";
import { IndividualProfilePage } from "./pages/IndividualProfilePage.jsx";
import { LoginPage } from "./pages/LoginPage.jsx";
import { NotFoundPage } from "./pages/NotFoundPage.jsx";
import { RegisterPage } from "./pages/RegisterPage.jsx";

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
