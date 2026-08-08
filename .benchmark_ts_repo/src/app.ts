import { UserCard } from "@components/UserCard";
import { UserService } from "@services/user";

export function bootstrap() {
  const service = new UserService();
  const u = service.getUser(1);
  UserCard({ user: u });
}
