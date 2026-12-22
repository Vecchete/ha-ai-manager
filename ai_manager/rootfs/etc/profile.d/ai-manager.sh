# Debian's /etc/profile gives a user who is not root no sbin folder, and the network tools are there.
for aim_folder in /usr/local/sbin /usr/sbin /sbin; do
    case ":${PATH}:" in
        *":${aim_folder}:"*) ;;
        *) PATH="${PATH}:${aim_folder}" ;;
    esac
done
unset aim_folder
export PATH
