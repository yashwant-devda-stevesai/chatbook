import Swal from "sweetalert2";

export const showAlert = (title, text, icon, confirmButtonText = 'OK', callback = null) => {
    Swal.fire({
        title,
        text,
        icon,
        confirmButtonText,
    }).then((result) => {
        if (callback) {
            callback(result);
        }
    });
}