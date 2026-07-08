import React, { useState } from "react";
import Swal from "sweetalert2";
import { useNavigate, useLocation } from "react-router-dom";
import apiService from "../components/ApiService";

const ResetPassword = () => {
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  // Assuming the email is passed as a query parameter or via location state
  const email = location.state?.email || "";
  const handleSubmit = async () => {
    if (!password || !confirmPassword) {
      Swal.fire({
        title: "Error!",
        text: "Both password fields are required.",
        icon: "error",
        confirmButtonText: "OK",
      });
      return;
    }

    if (password !== confirmPassword) {
      Swal.fire({
        title: "Error!",
        text: "Passwords do not match.",
        icon: "error",
        confirmButtonText: "OK",
      });
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await apiService.post(
        `askpdf/api/auth/reset-password/`,
        { email, new_password: password, confirmPassword: confirmPassword }
      );

      if (response.status === 200) {
        Swal.fire({
          title: "Success!",
          text: "Your password has been reset successfully.",
          icon: "success",
          confirmButtonText: "OK",
        });
        navigate("/login"); // Redirect to login page after successful reset
      } else {
        Swal.fire({
          title: "Error!",
          text: "Failed to reset password. Please try again.",
          icon: "error",
          confirmButtonText: "OK",
        });
      }
    } catch (error) {
      Swal.fire({
        title: "Error!",
        text: "There was an error resetting your password. Please try again.",
        icon: "error",
        confirmButtonText: "OK",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-blue-50 p-4 sm:p-6 lg:p-8">
      <div className="p-6 sm:p-8 md:p-10 bg-white rounded-lg shadow-lg w-full max-w-xs sm:max-w-sm md:max-w-md">
        <h3 className="font-bold text-center text-xl sm:text-2xl md:text-3xl text-gray-800">
          Reset Password
        </h3>

        <div className="mt-6">
          <div className="mb-4">
            <input
              type="password"
              placeholder="New Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 p-2 py-3 w-full border border-[#b7b7b7] rounded-sm outline-none"
            />
          </div>
          <div className="mb-6">
            <input
              type="password"
              placeholder="Confirm New Password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="mt-1 p-2 py-3 w-full border border-[#b7b7b7] rounded-sm outline-none"
            />
          </div>
          <button
            onClick={handleSubmit}
            className="w-full py-2 sm:py-3 md:py-4 bg-gradient-to-r from-teal-400 to-blue-500 text-white text-sm sm:text-lg md:text-xl font-medium uppercase transition-all duration-500 hover:from-teal-500 hover:to-blue-600"
            disabled={isSubmitting}
          >
            {isSubmitting ? "Resetting Password..." : "Reset Password"}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ResetPassword;
