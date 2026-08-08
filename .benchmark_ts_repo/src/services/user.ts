import type { UserProfile, UserId } from "@models/user";
import { formatName } from "@utils";

export class UserService {
  private baseUrl: string = "/api/users";

  public getUser(id: UserId): UserProfile {
    const formatted = formatName("user-" + id);
    return { id: String(id), name: formatted, email: formatted + "@example.com" };
  }
}
