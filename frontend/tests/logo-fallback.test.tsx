import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Logo } from "@/components/brand/Logo";
describe("logo", () => { it("muestra LOCKUS si falla la imagen", () => { render(<Logo />); fireEvent.error(screen.getByRole("img", { name: "LOCKUS" })); expect(screen.getByText("LOCKUS")).toBeInTheDocument(); }); });
