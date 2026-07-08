import React, { useState } from "react";
import Sidebar from "../../components/Sidebar";
import ShowBook from "../../components/ShowBook";
import ChatBook from "../../components/ChatBook";

const Dashboard = () => {
  const [sidebarVisibility, setSidebarVisibility] = useState(true)

  return (
    <div className="flex">
      <Sidebar setSidebarVisibility={setSidebarVisibility} sidebarVisibility={sidebarVisibility} />
      <ShowBook setSidebarVisibility={setSidebarVisibility} sidebarVisibility={sidebarVisibility} />
      <ChatBook setSidebarVisibility={setSidebarVisibility} sidebarVisibility={sidebarVisibility} />
    </div>
  );
};

export default Dashboard;
