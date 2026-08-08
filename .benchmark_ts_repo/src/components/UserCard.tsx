import type { UserProfile } from "@models/user";
import { UserService } from "@services/user";

export function UserCard(props: { user: UserProfile }) {
  const service = new UserService();
  const data = service.getUser(props.user.id);
  return <div className="card"><h3>{data.name}</h3></div>;
}
