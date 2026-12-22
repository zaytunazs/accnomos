"use client";

import { useSyncExternalStore } from "react";
import { accessState, onAccess, type AccessState } from "@/lib/access";

const NONE: AccessState = { access: null, reminding: false };

export const useAccess = (): AccessState => useSyncExternalStore(onAccess, accessState, () => NONE);
