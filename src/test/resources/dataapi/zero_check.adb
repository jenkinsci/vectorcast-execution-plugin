package body Zero_Check is
   function Is_Zero (Value : Integer) return Boolean is
   begin
      if Value = 0 then
         return True;
      end if;
      return False;
   end Is_Zero;
end Zero_Check;
