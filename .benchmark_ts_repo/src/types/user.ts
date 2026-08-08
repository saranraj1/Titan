export interface UserProfile {
  id: string;
  name: string;
  email: string;
}

export type UserId = string | number;

export enum UserRole {
  Admin = "ADMIN",
  Member = "MEMBER"
}
