import { useEffect, useState } from "react";
import { matchApi } from "./api";

export default function useAuth() {
    const [token, setToken] = useState(() => sessionStorage.getItem("krikbuzz_token"));
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(!!token);

    function logout() {
        sessionStorage.removeItem("krikbuzz_token");
        setToken(null);
        setUser(null);
        setLoading(false);
    }

    function authenticate(data) {
        sessionStorage.setItem("krikbuzz_token", data.token);
        setToken(data.token);
        setUser(data.user);
        setLoading(false);
    }

    useEffect(() => {
        if (!token) return;
        let active = true;

        matchApi.me(token)
            .then(data => {
                if (active) setUser(data.user ?? data);
            })
            .catch(error => {
                if (active && error.status === 401) logout();
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        return () => { active = false; };
    }, [token]);

    return { token, user, loading, authenticate, logout };
}