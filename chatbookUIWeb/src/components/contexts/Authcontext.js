import React, { createContext, useState } from 'react'
import { useNavigate } from 'react-router-dom';


const AuthProvider = createContext();


const Authcontext = ({ children }) => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);
   

    return (
        <AuthProvider.Provider value={{ user, loading,setUser,setLoading }}>
          {children}
        </AuthProvider.Provider>
      );
}

export default Authcontext