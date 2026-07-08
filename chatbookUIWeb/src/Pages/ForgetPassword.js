import React, { useState } from "react";
import Swal from "sweetalert2";
import { useNavigate } from "react-router-dom";
import apiService from "../components/ApiService";

const ForgetPassword = () => {
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState(new Array(4).fill(""));
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [step, setStep] = useState(1); // Step 1: Email, Step 2: OTP
  const navigate = useNavigate();

  const handleEmailSubmit = async () => {
    if (!email) {
      Swal.fire({
        title: "Error!",
        text: "Please enter a valid email.",
        icon: "error",
        confirmButtonText: "OK",
      });
      return;
    }

    setIsSubmitting(true);

    try {
      // Use the apiService to make the POST request
      const response = await apiService.post('askpdf/api/auth/forget-password/', { email });

      if (response.status === 200) {
        Swal.fire({
          title: "OTP Sent!",
          text: `An OTP has been sent to ${email}. Please check your inbox.`,
          icon: "success",
          confirmButtonText: "OK",
        });
        setStep(2); // Move to OTP step
      } else {
        Swal.fire({
          title: "Error!",
          text: "Failed to send OTP. Please try again.",
          icon: "error",
          confirmButtonText: "OK",
        });
      }
    } catch (error) {
      console.error(error);
      Swal.fire({
        title: "Error!",
        text: error.response?.data?.error || 'An unexpected error occurred.',
        icon: "error",
        confirmButtonText: "OK",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleOtpSubmit = async () => {
    const otpCode = otp.join("");
    if (otpCode.length < 4) {
      Swal.fire({
        title: "Error!",
        text: "Please enter a valid 4-digit OTP.",
        icon: "error",
        confirmButtonText: "OK",
      });
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await apiService.post(
        `askpdf/api/verify-otp/`,
        { email, otp_code: otpCode }
      );

      if (response.status === 200) {
        Swal.fire({
          title: "Success!",
          text: "OTP verified successfully.",
          icon: "success",
          confirmButtonText: "OK",
        });
        navigate("/reset-password", { state: { email } }); // Redirect to reset password page
      } else {
        Swal.fire({
          title: "Error!",
          text: "Invalid OTP. Please try again.",
          icon: "error",
          confirmButtonText: "OK",
        });
      }
    } catch (error) {
      Swal.fire({
        title: "Error!",
        text: " Invalid OTP. Please try again.",
        icon: "error",
        confirmButtonText: "OK",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleChange = (element, index) => {
    if (isNaN(element.value)) return;
    setOtp(otp.map((d, idx) => (idx === index ? element.value : d)));

    if (element.nextSibling) {
      element.nextSibling.focus();
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-blue-50 p-4 sm:p-6 lg:p-8">
      <div className="p-6 sm:p-8 md:p-10 bg-white rounded-lg shadow-lg w-full max-w-xs sm:max-w-sm md:max-w-md">
        <h3 className="font-bold text-center text-xl sm:text-2xl md:text-3xl text-gray-800">
          Forget Password
        </h3>

        {step === 1 && (
          <div className="mt-6">
            <div className="mb-4">
              <input
                type="email"
                placeholder="Enter your email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 p-2 py-3 w-full border border-[#b7b7b7] rounded-sm outline-none"
              />
            </div>
            <button
              onClick={handleEmailSubmit}
              className="w-full py-2 sm:py-3 md:py-4 bg-[#1776fc] text-white text-sm sm:text-lg md:text-xl font-medium uppercase transition-all duration-500 hover:from-teal-500 hover:to-blue-600"
              disabled={isSubmitting}
            >
              {isSubmitting ? "Sending OTP..." : "Send OTP"}
            </button>
          </div>
        )}

        {step === 2 && (
          <div className="mt-6">
            <p className="text-center text-gray-600 mb-4">
              Enter the OTP sent to <strong>{email}</strong>
            </p>
            <div className="flex justify-center mb-6 gap-2">
              {otp.map((data, index) => (
                <input
                  key={index}
                  type="text"
                  maxLength="1"
                  className="w-10 h-10 text-center text-lg border-2 border-[#0cb6e0] focus:outline-none focus:border-[#578fff]"
                  value={data}
                  onChange={(e) => handleChange(e.target, index)}
                  onFocus={(e) => e.target.select()}
                />
              ))}
            </div>
            <button
              onClick={handleOtpSubmit}
              className="w-full py-2 sm:py-3 md:py-4 bg-gradient-to-r from-teal-400 to-blue-500 text-white text-sm sm:text-lg md:text-xl font-medium uppercase transition-all duration-500 hover:from-teal-500 hover:to-blue-600"
              disabled={isSubmitting}
            >
              {isSubmitting ? "Verifying OTP..." : "Verify OTP"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default ForgetPassword;

