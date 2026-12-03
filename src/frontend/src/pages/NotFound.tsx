import { Link } from "react-router-dom";
import { buttonVariants } from "@/components/ui/button";
import { PageHeader } from "@/components/common/primitives";

export default function NotFound() {
  return (
    <>
      <PageHeader overline="404" title="Page not found" description="This route does not exist in SentinelTrace." />
      <Link to="/" data-testid="notfound-home" className={buttonVariants({ variant: "outline", size: "sm" })}>Back to overview</Link>
    </>
  );
}
